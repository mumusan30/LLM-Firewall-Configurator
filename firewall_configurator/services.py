from .client import DEFAULT_GEMINI_MODEL_NAME, GenerationRequest, call_api_with_retry
from .device_profiles import DEFAULT_DEVICE_TYPE, normalize_device_type
from .models import DynamicNetworkRequirement, FirewallConfigReviewResult
from .prompts import (
    build_parser_system_instruction,
    build_script_generator_instruction,
    build_script_reviewer_instruction,
)


DEFAULT_MODEL_NAME = DEFAULT_GEMINI_MODEL_NAME


def parse_nl_to_dynamic_json(
    user_requirement: str,
    device_type: str = DEFAULT_DEVICE_TYPE,
    model_name: str | None = None,
) -> str:
    """Agent 1: parse natural-language requirements into structured JSON."""

    normalized_device_type = normalize_device_type(device_type)
    print("[Agent 1] 正在解析原始组网需求并提取需求边界...")
    request_data = GenerationRequest(
        system_instruction=build_parser_system_instruction(normalized_device_type),
        user_content=(
            "Device type:\n"
            f"{normalized_device_type}\n\n"
            "Original network requirement:\n"
            f"{user_requirement}"
        ),
        temperature=0.0,
        response_schema=DynamicNetworkRequirement,
        schema_name="dynamic_network_requirement",
    )
    return call_api_with_retry(request_data, model_name=model_name)


def generate_firewall_script_from_dynamic_json(
    json_data: str,
    capability_content: str,
    original_requirement: str,
    device_type: str = DEFAULT_DEVICE_TYPE,
    model_name: str | None = None,
) -> str:
    """Agent 2: generate firewall commands from structured JSON."""

    normalized_device_type = normalize_device_type(device_type)
    print("[Agent 2] 正在基于原始需求、任务流和能力集生成配置脚本...")
    request_data = GenerationRequest(
        system_instruction=build_script_generator_instruction(
            capability_content,
            normalized_device_type,
        ),
        user_content=(
            "Device type:\n"
            f"{normalized_device_type}\n\n"
            "Original network requirement:\n"
            f"{original_requirement}\n\n"
            "Structured JSON:\n"
            f"{json_data}"
        ),
        temperature=0.1,
    )
    return call_api_with_retry(request_data, model_name=model_name)


def review_and_repair_firewall_script(
    json_data: str,
    capability_content: str,
    original_requirement: str,
    initial_script: str,
    device_type: str = DEFAULT_DEVICE_TYPE,
    model_name: str | None = None,
) -> str:
    """Agent 3: review generated commands and repair implicit business gaps."""

    normalized_device_type = normalize_device_type(device_type)
    print("[Agent 3] 正在审查初版配置并补齐隐含业务闭环命令...")
    request_data = GenerationRequest(
        system_instruction=build_script_reviewer_instruction(
            capability_content,
            normalized_device_type,
        ),
        user_content=(
            "Device type:\n"
            f"{normalized_device_type}\n\n"
            "Original network requirement:\n"
            f"{original_requirement}\n\n"
            "Structured JSON:\n"
            f"{json_data}\n\n"
            "Initial config script:\n"
            f"{initial_script}"
        ),
        temperature=0.0,
        response_schema=FirewallConfigReviewResult,
        schema_name="firewall_config_review_result",
    )
    return call_api_with_retry(request_data, model_name=model_name)
