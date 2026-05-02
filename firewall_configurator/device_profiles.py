from dataclasses import dataclass
from textwrap import dedent


DEFAULT_DEVICE_TYPE = "huawei_usg6000f"


@dataclass(frozen=True)
class DeviceProfile:
    device_type: str
    display_name: str
    command_family: str
    forbidden_syntax: tuple[str, ...]
    capability_expectation: str
    device_specific_rules: tuple[str, ...] = ()


DEVICE_PROFILES: dict[str, DeviceProfile] = {
    "huawei_usg6000f": DeviceProfile(
        device_type="huawei_usg6000f",
        display_name="华为 USG6000F-S/eKitEngine 防火墙",
        command_family=(
            "华为 USG6000F-S/eKitEngine CLI，例如 firewall zone、security-policy、"
            "nat-policy、profile url-filter、engine configuration commit 等命令族。"
        ),
        forbidden_syntax=(
            "Cisco ASA access-list/access-group",
            "Cisco ASA object network/object-group",
            "Cisco ASA nat (inside,outside) 或 static/dynamic ASA NAT 语法",
            "Cisco ASA class-map/policy-map/service-policy",
        ),
        capability_expectation="能力集应覆盖华为 USG6000F-S/eKitEngine 的命令模板和配置层级。",
        device_specific_rules=(
            "目的 NAT 优先使用能力集中的 nat-policy 语法；除非能力集明确给出 nat server，否则不得用 nat server 替代 nat-policy。",
            "安全策略使用 security-policy/rule name 层级，不得输出 Cisco ASA access-list。",
            "URL/IPS/AV 等内容安全配置按华为 profile 与 engine configuration commit 语义处理。",
        ),
    ),
    "cisco_asa": DeviceProfile(
        device_type="cisco_asa",
        display_name="Cisco ASA 防火墙",
        command_family=(
            "Cisco ASA CLI，例如 object network、access-list、access-group、"
            "nat (inside,outside)、class-map/policy-map/service-policy 等命令族。"
        ),
        forbidden_syntax=(
            "华为 firewall zone",
            "华为 security-policy/rule name",
            "华为 nat-policy",
            "华为 profile url-filter/profile ips/profile av",
            "华为 engine configuration commit",
        ),
        capability_expectation="能力集应覆盖 Cisco ASA 的对象、ACL、NAT 与策略绑定命令模板。",
        device_specific_rules=(
            "访问控制使用 access-list/access-group 语义，不得输出华为 security-policy。",
            "NAT 使用 Cisco ASA nat/object network 语义，不得输出华为 nat-policy。",
        ),
    ),
}

DEVICE_TYPE_ALIASES = {
    "huawei": "huawei_usg6000f",
    "huawei_usg": "huawei_usg6000f",
    "usg6000f": "huawei_usg6000f",
    "ekitengine": "huawei_usg6000f",
    "cisco": "cisco_asa",
    "asa": "cisco_asa",
    "ciscoasa": "cisco_asa",
}


def normalize_device_type(device_type: str | None) -> str:
    normalized = (device_type or DEFAULT_DEVICE_TYPE).strip().lower().replace("-", "_")
    normalized = DEVICE_TYPE_ALIASES.get(normalized, normalized)
    if normalized not in DEVICE_PROFILES:
        supported = ", ".join(sorted(DEVICE_PROFILES))
        raise ValueError(f"Unsupported device_type '{device_type}'. Supported values: {supported}")
    return normalized


def get_device_profile(device_type: str | None) -> DeviceProfile:
    return DEVICE_PROFILES[normalize_device_type(device_type)]


def build_device_prompt_context(device_type: str | None) -> str:
    profile = get_device_profile(device_type)
    forbidden = "\n".join(f"- {item}" for item in profile.forbidden_syntax)
    device_rules = "\n".join(f"- {item}" for item in profile.device_specific_rules)
    return dedent(
        f"""
        【当前设备种类】
        device_type: {profile.device_type}
        设备名称: {profile.display_name}
        允许命令族: {profile.command_family}
        能力集期望: {profile.capability_expectation}

        【设备语法硬约束】
        - 入口 device_type 是设备种类的唯一主来源，不得从需求文档、参考配置或能力集文件名自行猜测或改写。
        - Agent 1 只能把入口 device_type 原样复制到结构化 JSON 顶层字段 device_type。
        - Agent 2 和 Agent 3 只能输出当前 device_type 对应设备的配置命令。
        - 禁止混用其他设备厂商或型号的语法；禁止语法包括：
        {forbidden}
        - 如果能力集与当前 device_type 明显冲突，不允许混合生成；Agent 2 输出 `# ERROR: device_type/capability mismatch`，Agent 3 在 JSON 中标记 needs_manual_input 并说明冲突。

        【当前设备专属规则】
        {device_rules}
        """
    ).strip()
