import csv
import io
import json
import re
import traceback
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .documents import read_document
from .pipeline import PipelinePaths, run_pipeline


CAPABILITY_FILE_PATH = "更新版eKitEngine USG6000F-S原子化设备功能.md"
DEFAULT_BATCH_ROOT = "batch_runs"
HUAWEI_REQUIREMENT_ROOT = Path("huawei")
HUAWEI_REFERENCE_ROOT = HUAWEI_REQUIREMENT_ROOT / "huawei参考配置"

SAMPLE_CASE_PATHS = {
    Path(r"huawei\安全策略\配置基于IP地址和端口的安全策略.docx"),
    Path(r"huawei\安全策略\配置基于应用的安全策略.docx"),
    Path(r"huawei\安全防护\配置每IP新建连接限速和新建会话抑制.docx"),
    Path(r"huawei\安全防护\配置FTP协议的ASPF.docx"),
    Path(r"huawei\内容安全\配置入侵防御.docx"),
}

KEY_COMMAND_PATTERNS = [
    ("security-policy", "security-policy"),
    ("profile ips", "profile ips"),
    ("profile av", "profile av"),
    ("profile url-filter", "profile url-filter"),
    ("application app", "application app"),
    ("application category", "application category"),
    ("nat-policy", "nat-policy"),
    ("firewall defend", "firewall defend"),
    ("firewall zone", "firewall zone"),
    ("ip address-set", "ip address-set"),
    ("ip service-set", "ip service-set"),
    ("engine configuration commit", "engine configuration commit"),
    ("time-range", "time-range"),
    ("portswitch", "portswitch"),
    ("detect-mode tap", "detect-mode tap"),
]
PLACEHOLDER_PATTERN = re.compile(r"<[^>\n]+>")
PROMPT_PREFIX_PATTERN = re.compile(r"^(<[^>]+>|\[[^\]]+\])\s*")
WHITESPACE_PATTERN = re.compile(r"\s+")

DIMENSION_PATTERNS = {
    "source_zone": ("source-zone",),
    "destination_zone": ("destination-zone",),
    "source_address": ("source-address",),
    "destination_address": ("destination-address",),
    "service": ("service ", "service\t"),
    "application": ("application app", "application category"),
    "time_range": ("time-range ", "time-range\t"),
    "url_category": ("profile url-filter", "url-filter "),
    "profile": ("profile ips", "profile av", "profile url-filter", "profile "),
}
IGNORED_CLI_LINES = {
    "#",
    "system-view",
    "quit",
    "return",
    "save",
}


@dataclass(frozen=True)
class BatchSample:
    category: str
    requirement_file_path: str

    @property
    def doc_name(self) -> str:
        return Path(self.requirement_file_path).name

    @property
    def stem(self) -> str:
        return Path(self.requirement_file_path).stem

    @property
    def case_dir_name(self) -> str:
        return f"{self.category}__{self.stem}"

    @property
    def reference_file_path(self) -> str:
        requirement_path = Path(self.requirement_file_path)
        relative_path = requirement_path.relative_to(HUAWEI_REQUIREMENT_ROOT)
        return str(HUAWEI_REFERENCE_ROOT / relative_path)


@dataclass(frozen=True)
class BatchCaseResult:
    category: str
    doc_name: str
    parse_status: str
    generate_status: str
    review_status: str
    review_finding_count: int
    review_repair_count: int
    json_size: int
    cfg_line_count: int
    expert_marker_count: int
    placeholder_count: int
    requirement_satisfaction: str
    reference_similarity: float
    notes: str
    risk_flags: str
    key_commands: str
    quality_note: str
    result_label: str
    case_dir: str
    error_message: str


def _discover_huawei_requirement_cases() -> list[BatchSample]:
    samples: list[BatchSample] = []
    for category_dir in sorted(HUAWEI_REQUIREMENT_ROOT.iterdir()):
        if not category_dir.is_dir() or category_dir == HUAWEI_REFERENCE_ROOT:
            continue
        for requirement_path in sorted(category_dir.glob("*.docx")):
            samples.append(
                BatchSample(
                    category=category_dir.name,
                    requirement_file_path=str(requirement_path),
                )
            )
    return samples


ALL_HUAWEI_CASES = _discover_huawei_requirement_cases()
SAMPLE_CASES = [
    sample for sample in ALL_HUAWEI_CASES if Path(sample.requirement_file_path) in SAMPLE_CASE_PATHS
]


def run_huawei_sample_batch(output_root: str | None = None) -> Path:
    return run_huawei_batch(
        cases=SAMPLE_CASES,
        output_root=output_root,
        batch_prefix="huawei_sample",
    )


def run_huawei_full_batch(output_root: str | None = None) -> Path:
    return run_huawei_batch(
        cases=ALL_HUAWEI_CASES,
        output_root=output_root,
        batch_prefix="huawei_full",
    )


def run_huawei_batch(
    cases: list[BatchSample] | None = None,
    output_root: str | None = None,
    batch_prefix: str = "huawei_batch",
) -> Path:
    selected_cases = cases or ALL_HUAWEI_CASES
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    batch_root = Path(output_root or DEFAULT_BATCH_ROOT) / f"{batch_prefix}_{timestamp}"
    cases_root = batch_root / "cases"
    cases_root.mkdir(parents=True, exist_ok=True)

    results: list[BatchCaseResult] = []

    for sample in selected_cases:
        case_dir = cases_root / sample.case_dir_name
        case_dir.mkdir(parents=True, exist_ok=True)
        results.append(_run_single_case(sample, case_dir))

    _write_summary_csv(batch_root / "summary.csv", results)
    _write_summary_md(batch_root / "summary.md", results)
    return batch_root


def _run_single_case(sample: BatchSample, case_dir: Path) -> BatchCaseResult:
    output_json_path = case_dir / "result.json"
    output_initial_cfg_path = case_dir / "result.initial.cfg"
    output_cfg_path = case_dir / "result.cfg"
    output_review_json_path = case_dir / "result.review.json"
    log_path = case_dir / "run.log"
    buffer = io.StringIO()
    error_message = ""

    paths = PipelinePaths(
        capability_file_path=CAPABILITY_FILE_PATH,
        requirement_file_path=sample.requirement_file_path,
        output_cfg_path=str(output_cfg_path),
        output_json_path=str(output_json_path),
        output_initial_cfg_path=str(output_initial_cfg_path),
        output_review_json_path=str(output_review_json_path),
        device_type="huawei_usg6000f",
    )

    try:
        with redirect_stdout(buffer), redirect_stderr(buffer):
            run_pipeline(paths)
    except Exception as error:
        error_message = str(error)
        buffer.write("\n[batch-runner] exception\n")
        buffer.write(traceback.format_exc())

    log_path.write_text(buffer.getvalue(), encoding="utf-8")

    json_text = _read_if_exists(output_json_path)
    cfg_text = _read_if_exists(output_cfg_path)
    review_text = _read_if_exists(output_review_json_path)
    parse_status = "success" if json_text else "failed"
    generate_status = "success" if cfg_text else "failed"

    parsed_payload = _parse_json_payload(json_text)
    review_payload = _parse_json_payload(review_text)
    review_status = _extract_review_status(review_payload)
    review_finding_count = _count_review_list(review_payload, "findings")
    review_repair_count = _count_review_list(review_payload, "repair_actions")
    risk_flags = _build_risk_flags(parsed_payload, cfg_text)
    requirement_satisfaction = _build_requirement_satisfaction(
        parse_status,
        generate_status,
        risk_flags,
    )
    reference_similarity = _compute_reference_similarity(sample, cfg_text)
    key_commands = _extract_key_commands(cfg_text)
    notes = _build_notes(parsed_payload, cfg_text)
    quality_note = _build_quality_note(
        parse_status,
        generate_status,
        cfg_text,
        risk_flags,
        reference_similarity,
    )
    result_label = "成功" if generate_status == "success" else "失败"

    return BatchCaseResult(
        category=sample.category,
        doc_name=sample.doc_name,
        parse_status=parse_status,
        generate_status=generate_status,
        review_status=review_status,
        review_finding_count=review_finding_count,
        review_repair_count=review_repair_count,
        json_size=len(json_text.encode("utf-8")) if json_text else 0,
        cfg_line_count=_count_lines(cfg_text),
        expert_marker_count=cfg_text.count("# [Auto-Generated by Expert Knowledge]"),
        placeholder_count=len(PLACEHOLDER_PATTERN.findall(cfg_text)),
        requirement_satisfaction=requirement_satisfaction,
        reference_similarity=reference_similarity,
        notes=notes,
        risk_flags=", ".join(risk_flags) if risk_flags else "none",
        key_commands=key_commands,
        quality_note=quality_note,
        result_label=result_label,
        case_dir=str(case_dir),
        error_message=error_message,
    )


def _read_if_exists(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _parse_json_payload(text: str) -> dict[str, Any]:
    if not text:
        return {}
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _extract_review_status(review_payload: dict[str, Any]) -> str:
    if not review_payload:
        return "not_run"
    status = str(review_payload.get("review_status", "")).strip()
    if status:
        return status
    if review_payload.get("error"):
        return "review_failed"
    return "unknown"


def _count_review_list(review_payload: dict[str, Any], key: str) -> int:
    values = review_payload.get(key)
    return len(values) if isinstance(values, list) else 0


def _count_lines(text: str) -> int:
    if not text:
        return 0
    return len(text.splitlines())


def _extract_key_commands(cfg_text: str) -> str:
    if not cfg_text:
        return "none"
    hits = [label for needle, label in KEY_COMMAND_PATTERNS if needle in cfg_text]
    return ", ".join(hits) if hits else "none"


def _build_notes(parsed_payload: dict[str, Any], cfg_text: str) -> str:
    if not cfg_text:
        return "no_output"

    flags: list[str] = []
    if "security-policy" in cfg_text:
        flags.append("has_security_policy")
    if "profile ips" in cfg_text:
        flags.append("has_profile_ips")
    if "application app" in cfg_text or "application category" in cfg_text:
        flags.append("has_application_rule")
    if "nat-policy" in cfg_text:
        flags.append("has_nat_policy")
    if "engine configuration commit" in cfg_text:
        flags.append("has_engine_commit")

    if _has_required_metadata(parsed_payload):
        flags.append("has_requirement_metadata")

    return ", ".join(flags) if flags else "no_flags"


def _has_required_metadata(parsed_payload: dict[str, Any]) -> bool:
    execution_steps = parsed_payload.get("execution_steps")
    if not isinstance(execution_steps, list) or not execution_steps:
        return False

    required_fields = {
        "intent_type",
        "scope_mode",
        "must_not_expand_scope",
        "requirement_evidence",
        "required_match_dimensions",
        "activation_requirements",
    }
    for step in execution_steps:
        if not isinstance(step, dict):
            return False
        if not required_fields.issubset(step):
            return False
    return True


def _build_risk_flags(parsed_payload: dict[str, Any], cfg_text: str) -> list[str]:
    if not cfg_text:
        return ["no_output"]

    risk_flags: list[str] = []
    execution_steps = parsed_payload.get("execution_steps")
    if not isinstance(execution_steps, list):
        execution_steps = []

    required_dimensions = _collect_required_dimensions(execution_steps)
    missing_dimensions = [
        dimension
        for dimension in required_dimensions
        if not _dimension_present_in_cfg(dimension, cfg_text)
    ]
    if missing_dimensions:
        risk_flags.append("has_missing_match_dimension")

    activation_requirements = _collect_activation_requirements(execution_steps)
    if any(
        requirement == "engine configuration commit"
        for requirement in activation_requirements
    ) and "engine configuration commit" not in cfg_text.lower():
        risk_flags.append("has_missing_activation_dependency")

    explicit_any_allowed = any(
        isinstance(step, dict)
        and str(step.get("scope_mode", "")).lower() == "explicit_any"
        and str(step.get("intent_type", "")).lower() in {"allow", "deny", "inspect", "protect"}
        for step in execution_steps
    )

    if _has_overbroad_permit(cfg_text):
        risk_flags.append("has_overbroad_permit")
        if not explicit_any_allowed:
            risk_flags.append("has_unjustified_catch_all")

    if "has_missing_match_dimension" in risk_flags or "has_unjustified_catch_all" in risk_flags:
        risk_flags.append("has_requirement_scope_loss")

    return risk_flags


def _collect_required_dimensions(execution_steps: list[Any]) -> set[str]:
    dimensions: set[str] = set()
    for step in execution_steps:
        if not isinstance(step, dict):
            continue
        values = step.get("required_match_dimensions")
        if not isinstance(values, list):
            continue
        for value in values:
            if isinstance(value, str) and value:
                dimensions.add(value)
    return dimensions


def _collect_activation_requirements(execution_steps: list[Any]) -> set[str]:
    requirements: set[str] = set()
    for step in execution_steps:
        if not isinstance(step, dict):
            continue
        values = step.get("activation_requirements")
        if not isinstance(values, list):
            continue
        for value in values:
            if isinstance(value, str) and value:
                requirements.add(value.strip().lower())
    return requirements


def _dimension_present_in_cfg(dimension: str, cfg_text: str) -> bool:
    patterns = DIMENSION_PATTERNS.get(dimension)
    if not patterns:
        return True

    lowered_cfg = cfg_text.lower()
    return any(pattern in lowered_cfg for pattern in patterns)


def _has_overbroad_permit(cfg_text: str) -> bool:
    for block in _extract_security_policy_rule_blocks(cfg_text):
        lowered_lines = [line.lower() for line in block]
        if "action permit" not in lowered_lines:
            continue

        has_boundary = any(
            line.startswith(
                (
                    "source-address",
                    "destination-address",
                    "service ",
                    "application ",
                    "time-range",
                    "profile ",
                )
            )
            for line in lowered_lines
        )
        if not has_boundary:
            return True
    return False


def _extract_security_policy_rule_blocks(cfg_text: str) -> list[list[str]]:
    lines = cfg_text.splitlines()
    in_security_policy = False
    current_block: list[str] = []
    blocks: list[list[str]] = []

    for raw_line in lines:
        stripped = raw_line.strip()
        if stripped.lower() == "security-policy":
            in_security_policy = True
            current_block = []
            continue

        if not in_security_policy:
            continue

        if stripped.startswith("rule name "):
            if current_block:
                blocks.append(current_block)
            current_block = [stripped]
            continue

        if stripped == "#":
            if current_block:
                blocks.append(current_block)
                current_block = []
            continue

        if current_block and stripped:
            current_block.append(stripped)

    if current_block:
        blocks.append(current_block)

    return blocks


def _build_requirement_satisfaction(
    parse_status: str,
    generate_status: str,
    risk_flags: list[str],
) -> str:
    if parse_status != "success" or generate_status != "success":
        return "failed"

    critical_flags = {
        "has_overbroad_permit",
        "has_unjustified_catch_all",
        "has_requirement_scope_loss",
    }
    moderate_flags = {
        "has_missing_match_dimension",
        "has_missing_activation_dependency",
    }

    if any(flag in critical_flags for flag in risk_flags):
        return "low"
    if any(flag in moderate_flags for flag in risk_flags):
        return "medium"
    return "high"


def _compute_reference_similarity(sample: BatchSample, cfg_text: str) -> float:
    if not cfg_text:
        return 0.0

    reference_path = Path(sample.reference_file_path)
    if not reference_path.exists():
        return 0.0

    reference_text = read_document(str(reference_path))
    reference_lines = _extract_reference_cli_lines(reference_text)
    generated_lines = _extract_generated_cli_lines(cfg_text)

    if not reference_lines:
        return 0.0

    reference_set = set(reference_lines)
    matched = sum(1 for line in generated_lines if line in reference_set)
    return round(matched / len(reference_lines), 3)


def _extract_reference_cli_lines(reference_text: str) -> list[str]:
    config_section_started = False
    extracted: list[str] = []

    for raw_line in reference_text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue

        if stripped == "配置脚本":
            config_section_started = True
            continue

        if stripped.startswith("<") or stripped.startswith("["):
            command = PROMPT_PREFIX_PATTERN.sub("", stripped).strip()
            normalized = _normalize_cli_line(command)
            if normalized:
                extracted.append(normalized)
            continue

        if config_section_started:
            normalized = _normalize_cli_line(stripped)
            if normalized:
                extracted.append(normalized)

    return extracted


def _extract_generated_cli_lines(cfg_text: str) -> list[str]:
    extracted: list[str] = []
    for raw_line in cfg_text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("# [Auto-Generated"):
            continue
        normalized = _normalize_cli_line(stripped)
        if normalized:
            extracted.append(normalized)
    return extracted


def _normalize_cli_line(text: str) -> str:
    lowered = WHITESPACE_PATTERN.sub(" ", text.strip().lower())
    if not lowered or lowered in IGNORED_CLI_LINES:
        return ""
    if lowered.startswith(("display ", "undo portswitch", "sysname ")):
        return ""
    return lowered


def _build_quality_note(
    parse_status: str,
    generate_status: str,
    cfg_text: str,
    risk_flags: list[str],
    reference_similarity: float,
) -> str:
    if parse_status != "success":
        return "解析失败，未生成可观察结果。"
    if generate_status != "success":
        return "JSON 已生成，但配置脚本生成失败。"
    if not cfg_text:
        return "配置脚本为空，需要人工复核。"

    if "has_unjustified_catch_all" in risk_flags or "has_overbroad_permit" in risk_flags:
        return "存在范围放宽风险，需求满足度偏低。"
    if "has_missing_activation_dependency" in risk_flags:
        return "存在功能前置或激活命令缺失风险。"
    if "has_missing_match_dimension" in risk_flags:
        return "存在匹配维度缺失风险，需人工复核关键限制条件。"
    if reference_similarity < 0.3:
        return "需求满足风险不高，但与参考配置写法差异较大。"
    return "需求边界看起来较完整，输出相对稳定。"


def _write_summary_csv(path: Path, results: list[BatchCaseResult]) -> None:
    fieldnames = [
        "category",
        "doc_name",
        "parse_status",
        "generate_status",
        "review_status",
        "review_finding_count",
        "review_repair_count",
        "json_size",
        "cfg_line_count",
        "expert_marker_count",
        "placeholder_count",
        "requirement_satisfaction",
        "reference_similarity",
        "notes",
        "risk_flags",
        "key_commands",
        "quality_note",
        "result_label",
        "case_dir",
        "error_message",
    ]

    with path.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for result in results:
            writer.writerow(result.__dict__)


def _write_summary_md(path: Path, results: list[BatchCaseResult]) -> None:
    lines = [
        "# Huawei Batch Summary",
        "",
        f"- Total cases: {len(results)}",
        f"- Successful generations: {sum(1 for item in results if item.generate_status == 'success')}",
        f"- Parse failures: {sum(1 for item in results if item.parse_status != 'success')}",
        "",
    ]

    for result in results:
        lines.extend(
            [
                f"## {result.category} / {result.doc_name}",
                f"Result: {result.result_label}",
                f"Requirement satisfaction: {result.requirement_satisfaction}",
                f"Reference similarity: {result.reference_similarity}",
                f"Review: status={result.review_status}, findings={result.review_finding_count}, "
                f"repairs={result.review_repair_count}",
                f"Key commands: {result.key_commands}",
                f"Quality note: {result.quality_note}",
                f"Risk flags: {result.risk_flags}",
                f"Metrics: parse={result.parse_status}, generate={result.generate_status}, "
                f"expert_markers={result.expert_marker_count}, placeholders={result.placeholder_count}, "
                f"cfg_lines={result.cfg_line_count}",
                f"Notes: {result.notes}",
                f"Artifacts: `{result.case_dir}`",
            ]
        )
        if result.error_message:
            lines.append(f"Error: {result.error_message}")
        lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")
