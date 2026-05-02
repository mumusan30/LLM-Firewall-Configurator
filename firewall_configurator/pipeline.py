import json
from dataclasses import dataclass
from pathlib import Path

from .device_profiles import DEFAULT_DEVICE_TYPE, normalize_device_type
from .documents import read_document
from .services import (
    generate_firewall_script_from_dynamic_json,
    parse_nl_to_dynamic_json,
    review_and_repair_firewall_script,
)


DEFAULT_CAPABILITY_PLACEHOLDER = "请补充标准的防火墙能力集规则"


@dataclass(frozen=True)
class PipelinePaths:
    capability_file_path: str
    requirement_file_path: str
    output_cfg_path: str
    output_json_path: str
    output_initial_cfg_path: str | None = None
    output_review_json_path: str | None = None
    device_type: str = DEFAULT_DEVICE_TYPE


@dataclass(frozen=True)
class PipelineResult:
    parsed_json: str
    formatted_json: str
    initial_script: str
    review_json: str
    final_script: str
    output_initial_cfg_path: str
    output_review_json_path: str
    output_cfg_path: str
    output_json_path: str
    device_type: str


def run_pipeline(paths: PipelinePaths) -> PipelineResult:
    device_type = normalize_device_type(paths.device_type)
    print("\n================ [流水线启动] ================")
    _ensure_parent_directory(paths.output_cfg_path)
    _ensure_parent_directory(paths.output_json_path)
    output_initial_cfg_path = _derive_initial_cfg_path(paths)
    output_review_json_path = _derive_review_json_path(paths)
    _ensure_parent_directory(output_initial_cfg_path)
    _ensure_parent_directory(output_review_json_path)

    print("正在读取外部文档素材...")
    capability_content = _load_capability_content(paths.capability_file_path)
    user_requirement_content = read_document(paths.requirement_file_path)

    parsed_json_str = parse_nl_to_dynamic_json(
        user_requirement_content,
        device_type=device_type,
    )
    _raise_if_error(parsed_json_str, "阶段一提取失败")
    parsed_json_str = _ensure_device_type_in_json(parsed_json_str, device_type)

    formatted_json = _format_json(parsed_json_str)
    print("\n================ [中间产物: 结构化任务流] ================")
    print(formatted_json)

    _write_text(paths.output_json_path, formatted_json)
    print(f"\n中间 JSON 数据已成功保存至：{paths.output_json_path}")

    print("\n================ [代码生成阶段] ================")
    raw_script = generate_firewall_script_from_dynamic_json(
        parsed_json_str,
        capability_content,
        user_requirement_content,
        device_type=device_type,
    )
    _raise_if_error(raw_script, "阶段二生成失败")

    initial_script = clean_generated_script(raw_script)
    _write_text(output_initial_cfg_path, initial_script)
    print(f"初版配置脚本已保存至：{output_initial_cfg_path}")

    print("\n================ [配置审查与修复阶段] ================")
    review_json, final_script = _review_and_repair_or_fallback(
        parsed_json_str,
        capability_content,
        user_requirement_content,
        initial_script,
        device_type,
    )
    _write_text(output_review_json_path, review_json)
    _write_text(paths.output_cfg_path, final_script)
    print(f"最终配置脚本已自动生成并保存至：{paths.output_cfg_path}")

    return PipelineResult(
        parsed_json=parsed_json_str,
        formatted_json=formatted_json,
        initial_script=initial_script,
        review_json=review_json,
        final_script=final_script,
        output_initial_cfg_path=output_initial_cfg_path,
        output_review_json_path=output_review_json_path,
        output_cfg_path=paths.output_cfg_path,
        output_json_path=paths.output_json_path,
        device_type=device_type,
    )


def clean_generated_script(raw_script: str) -> str:
    return raw_script.replace("```text\n", "").replace("```", "").strip()


def _review_and_repair_or_fallback(
    parsed_json_str: str,
    capability_content: str,
    user_requirement_content: str,
    initial_script: str,
    device_type: str,
) -> tuple[str, str]:
    raw_review = review_and_repair_firewall_script(
        parsed_json_str,
        capability_content,
        user_requirement_content,
        initial_script,
        device_type=device_type,
    )

    try:
        _raise_if_error(raw_review, "阶段三审查失败")
        review_payload = json.loads(_strip_markdown_json_fence(raw_review))
    except Exception as error:
        print(f"[Agent 3] 审查失败，最终配置回退为初版配置：{error}")
        fallback_payload = {
            "review_status": "review_failed",
            "findings": [],
            "repair_actions": [],
            "repaired_config": initial_script,
            "error": str(error),
        }
        return json.dumps(fallback_payload, indent=2, ensure_ascii=False), initial_script

    if not isinstance(review_payload, dict):
        fallback_payload = {
            "review_status": "review_failed",
            "findings": [],
            "repair_actions": [],
            "repaired_config": initial_script,
            "error": "Agent 3 输出不是 JSON 对象。",
        }
        return json.dumps(fallback_payload, indent=2, ensure_ascii=False), initial_script

    repaired_config = str(review_payload.get("repaired_config") or "").strip()
    if not repaired_config:
        review_payload["review_status"] = "review_failed"
        review_payload["repaired_config"] = initial_script
        review_payload["error"] = "Agent 3 未返回 repaired_config，最终配置回退为初版配置。"
        repaired_config = initial_script

    final_script = clean_generated_script(repaired_config)
    final_script, topology_guard_notes = _preserve_declared_interface_zones(
        parsed_json_str,
        final_script,
    )
    if topology_guard_notes:
        review_payload["review_status"] = "needs_manual_input"
        review_payload.setdefault("postprocess_warnings", []).extend(topology_guard_notes)
        findings = review_payload.setdefault("findings", [])
        if isinstance(findings, list):
            for note in topology_guard_notes:
                findings.append(
                    {
                        "category": "topology_guard",
                        "severity": "high",
                        "description": note,
                        "evidence": "global_blueprint.zone_interface_mapping",
                        "missing_parameters": [],
                        "uses_placeholder": False,
                    }
                )
    review_payload["repaired_config"] = final_script
    return json.dumps(review_payload, indent=2, ensure_ascii=False), final_script


def _load_capability_content(file_path: str) -> str:
    path = Path(file_path)
    if path.exists():
        return read_document(file_path)
    return DEFAULT_CAPABILITY_PLACEHOLDER


def _derive_initial_cfg_path(paths: PipelinePaths) -> str:
    if paths.output_initial_cfg_path:
        return paths.output_initial_cfg_path
    return _derive_sibling_path(paths.output_cfg_path, ".initial.cfg")


def _derive_review_json_path(paths: PipelinePaths) -> str:
    if paths.output_review_json_path:
        return paths.output_review_json_path
    return _derive_sibling_path(paths.output_cfg_path, ".review.json")


def _derive_sibling_path(file_path: str, suffix: str) -> str:
    path = Path(file_path)
    return str(path.with_name(f"{path.stem}{suffix}"))


def _ensure_device_type_in_json(parsed_json_str: str, device_type: str) -> str:
    try:
        payload = json.loads(parsed_json_str)
    except json.JSONDecodeError:
        return parsed_json_str

    if not isinstance(payload, dict):
        return parsed_json_str

    payload["device_type"] = device_type
    return json.dumps(payload, indent=2, ensure_ascii=False)


def _preserve_declared_interface_zones(
    parsed_json_str: str,
    cfg_text: str,
) -> tuple[str, list[str]]:
    declared_mappings = _extract_declared_interface_zones(parsed_json_str)
    if not declared_mappings:
        return cfg_text, []

    lines = cfg_text.splitlines()
    kept_lines: list[str] = []
    current_zone: str | None = None
    notes: list[str] = []
    present: set[tuple[str, str]] = set()
    emitted_declared_bindings: set[tuple[str, str]] = set()

    for raw_line in lines:
        stripped = raw_line.strip()
        lowered = stripped.lower()
        if stripped == "#":
            current_zone = None
            kept_lines.append(raw_line)
            continue

        if lowered.startswith("firewall zone "):
            current_zone = _normalize_name(stripped[len("firewall zone ") :])
            kept_lines.append(raw_line)
            continue

        add_interface = _extract_add_interface(stripped)
        if add_interface and current_zone:
            normalized_interface = _normalize_name(add_interface)
            declared_zone = declared_mappings.get(normalized_interface)
            if declared_zone and current_zone != _normalize_name(declared_zone):
                notes.append(
                    f"Agent 3 attempted to bind {add_interface} to zone {current_zone}, "
                    f"but the parsed requirement declares zone {declared_zone}; the binding was removed."
                )
                continue
            if declared_zone:
                binding = (normalized_interface, _normalize_name(declared_zone))
                present.add(binding)
                if binding in emitted_declared_bindings:
                    notes.append(
                        f"Removed duplicate declared interface binding {add_interface} "
                        f"from zone {declared_zone}."
                    )
                    continue
                emitted_declared_bindings.add(binding)
            kept_lines.append(raw_line)
            continue

        undo_interface = _extract_undo_add_interface(stripped)
        if undo_interface:
            normalized_interface = _normalize_name(undo_interface)
            declared_zone = declared_mappings.get(normalized_interface)
            if declared_zone:
                notes.append(
                    f"Agent 3 attempted to remove declared interface binding "
                    f"{undo_interface} from zone {declared_zone}; the command was removed."
                )
                continue

        kept_lines.append(raw_line)

    for normalized_interface, declared_zone in declared_mappings.items():
        normalized_zone = _normalize_name(declared_zone)
        if (normalized_interface, normalized_zone) in present:
            continue

        interface_name = _find_declared_interface_name(parsed_json_str, normalized_interface)
        kept_lines = _insert_interface_binding(
            kept_lines,
            declared_zone,
            interface_name,
        )
        notes.append(
            f"Restored declared interface binding {interface_name} to zone {declared_zone}."
        )

    return "\n".join(kept_lines).strip(), notes


def _extract_declared_interface_zones(parsed_json_str: str) -> dict[str, str]:
    try:
        payload = json.loads(parsed_json_str)
    except json.JSONDecodeError:
        return {}

    mappings = (
        payload.get("global_blueprint", {}).get("zone_interface_mapping", [])
        if isinstance(payload, dict)
        else []
    )
    if not isinstance(mappings, list):
        return {}

    declared: dict[str, str] = {}
    for item in mappings:
        if not isinstance(item, dict):
            continue
        interface_name = str(item.get("interface_name") or "").strip()
        zone_name = str(item.get("zone_name") or "").strip()
        if interface_name and zone_name:
            declared[_normalize_name(interface_name)] = zone_name
    return declared


def _find_declared_interface_name(parsed_json_str: str, normalized_interface: str) -> str:
    try:
        payload = json.loads(parsed_json_str)
    except json.JSONDecodeError:
        return normalized_interface

    mappings = (
        payload.get("global_blueprint", {}).get("zone_interface_mapping", [])
        if isinstance(payload, dict)
        else []
    )
    if not isinstance(mappings, list):
        return normalized_interface

    for item in mappings:
        if not isinstance(item, dict):
            continue
        interface_name = str(item.get("interface_name") or "").strip()
        if _normalize_name(interface_name) == normalized_interface:
            return interface_name
    return normalized_interface


def _insert_interface_binding(lines: list[str], zone_name: str, interface_name: str) -> list[str]:
    normalized_zone = _normalize_name(zone_name)
    insert_at: int | None = None
    in_target_zone = False

    for index, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        lowered = stripped.lower()
        if lowered.startswith("firewall zone "):
            if in_target_zone:
                break
            in_target_zone = _normalize_name(stripped[len("firewall zone ") :]) == normalized_zone
            if in_target_zone:
                insert_at = index + 1
            continue

        if in_target_zone:
            if stripped == "#":
                break
            if stripped.lower().startswith("add interface "):
                insert_at = index + 1

    if insert_at is not None:
        updated = list(lines)
        updated.insert(insert_at, f" add interface {interface_name}")
        return updated

    updated = list(lines)
    if updated and updated[-1].strip() != "#":
        updated.append("#")
    updated.extend([f"firewall zone {zone_name}", f" add interface {interface_name}"])
    return updated


def _extract_add_interface(stripped_line: str) -> str | None:
    lowered = stripped_line.lower()
    if not lowered.startswith("add interface "):
        return None
    return stripped_line[len("add interface ") :].split("#", 1)[0].strip()


def _extract_undo_add_interface(stripped_line: str) -> str | None:
    lowered = stripped_line.lower()
    if not lowered.startswith("undo add interface "):
        return None
    return stripped_line[len("undo add interface ") :].split("#", 1)[0].strip()


def _normalize_name(value: str) -> str:
    normalized = value.strip().lower().replace(" ", "")
    if normalized.startswith("gigabitethernet"):
        return f"ge{normalized[len('gigabitethernet') :]}"
    return normalized


def _format_json(parsed_json_str: str) -> str:
    try:
        json_obj = json.loads(parsed_json_str)
    except json.JSONDecodeError as error:
        raise ValueError("Agent 1 输出格式损坏。") from error

    return json.dumps(json_obj, indent=2, ensure_ascii=False)


def _strip_markdown_json_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines:
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return stripped


def _raise_if_error(response_text: str, stage_name: str) -> None:
    try:
        payload = json.loads(response_text)
    except json.JSONDecodeError:
        return

    if isinstance(payload, dict) and "error" in payload:
        raise RuntimeError(f"{stage_name}：{payload['error']}")


def _ensure_parent_directory(file_path: str) -> None:
    parent = Path(file_path).parent
    if str(parent) and str(parent) != ".":
        parent.mkdir(parents=True, exist_ok=True)


def _write_text(file_path: str, content: str) -> None:
    Path(file_path).write_text(content, encoding="utf-8")
