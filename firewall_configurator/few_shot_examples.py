import json
from dataclasses import dataclass
from textwrap import dedent
from typing import Any


@dataclass(frozen=True)
class ParserFewShotExample:
    requirement_text: str
    structured_json: dict[str, Any]

    def render(self) -> str:
        rendered_json = json.dumps(
            self.structured_json,
            ensure_ascii=False,
            indent=2,
        )
        return dedent(
            f"""
            【固定参考示例】
            示例需求：
            {self.requirement_text}

            示例输出 JSON：
            ```json
            {rendered_json}
            ```
            """
        ).strip()


@dataclass(frozen=True)
class GeneratorFewShotExample:
    requirement_text: str
    structured_json: dict[str, Any]
    final_cfg: str

    def render(self) -> str:
        rendered_json = json.dumps(
            self.structured_json,
            ensure_ascii=False,
            indent=2,
        )
        return dedent(
            f"""
            【固定参考示例】
            示例原始需求：
            {self.requirement_text}

            示例结构化 JSON：
            ```json
            {rendered_json}
            ```

            示例配置输出：
            ```text
            {self.final_cfg}
            ```
            """
        ).strip()


IP_PORT_REQUIREMENT_TEXT = dedent(
    """
    组网中有两台业务服务器，其中 Server1 通过 TCP 8888 端口提供服务，Server2 通过 UDP 6666 端口提供服务。
    需要通过防火墙进行访问控制，在 08:00 到 17:00 期间禁止 IP 地址为 10.1.1.2、10.2.1.2 的两台 PC 使用这两台服务器提供的服务。
    其他 PC 在任何时间都可以访问这两台服务器提供的对应服务。
    本例中 GE0/0/1 属于 DMZ，地址为 10.2.0.1/24；GE0/0/2 和 GE0/0/3 属于 Trust，地址分别为 10.1.1.1/24 和 10.2.1.1/24。
    Server1 地址为 10.2.0.10，Server2 地址为 10.2.0.11。
    """
).strip()

IP_PORT_STRUCTURED_JSON: dict[str, Any] = {
    "global_blueprint": {
        "zone_interface_mapping": [
            {
                "zone_name": "DMZ",
                "interface_name": "GE0/0/1",
                "ip_address": "10.2.0.1 24",
            },
            {
                "zone_name": "Trust",
                "interface_name": "GE0/0/2",
                "ip_address": "10.1.1.1 24",
            },
            {
                "zone_name": "Trust",
                "interface_name": "GE0/0/3",
                "ip_address": "10.2.1.1 24",
            },
        ],
        "core_assets": [
            {"key": "Server1", "value": "10.2.0.10"},
            {"key": "Server2", "value": "10.2.0.11"},
        ],
        "user_groups": [
            {"key": "Restricted_PC_Group", "value": "10.1.1.2, 10.2.1.2"},
        ],
    },
    "global_dependencies": [],
    "execution_steps": [
        {
            "task_name": "Create_Restricted_PC_Set",
            "module_type": "Object-Management",
            "action_intent": "Create an address object set for the restricted PCs.",
            "intent_type": "object_create",
            "scope_mode": "exact_match",
            "must_not_expand_scope": False,
            "requirement_evidence": "禁止 IP 地址为 10.1.1.2、10.2.1.2 的两台 PC 使用这两台服务器提供的服务。",
            "required_match_dimensions": ["source_address"],
            "activation_requirements": [],
            "extracted_parameters": [
                {"key": "Address_Set_Name", "value": "server_deny"},
                {"key": "Entry_0", "value": "10.1.1.2/32"},
                {"key": "Entry_1", "value": "10.2.1.2/32"},
            ],
        },
        {
            "task_name": "Create_Server1_Service_Object",
            "module_type": "Object-Management",
            "action_intent": "Create the custom service object for Server1.",
            "intent_type": "object_create",
            "scope_mode": "exact_match",
            "must_not_expand_scope": False,
            "requirement_evidence": "Server1 通过 TCP 8888 端口提供服务。",
            "required_match_dimensions": ["service"],
            "activation_requirements": [],
            "extracted_parameters": [
                {"key": "Service_Set_Name", "value": "server1_port"},
                {
                    "key": "Service_Definition",
                    "value": "TCP destination-port 8888",
                },
            ],
        },
        {
            "task_name": "Create_Server2_Service_Object",
            "module_type": "Object-Management",
            "action_intent": "Create the custom service object for Server2.",
            "intent_type": "object_create",
            "scope_mode": "exact_match",
            "must_not_expand_scope": False,
            "requirement_evidence": "Server2 通过 UDP 6666 端口提供服务。",
            "required_match_dimensions": ["service"],
            "activation_requirements": [],
            "extracted_parameters": [
                {"key": "Service_Set_Name", "value": "server2_port"},
                {
                    "key": "Service_Definition",
                    "value": "UDP destination-port 6666",
                },
            ],
        },
        {
            "task_name": "Create_Time_Range",
            "module_type": "Object-Management",
            "action_intent": "Create the restricted time range.",
            "intent_type": "object_create",
            "scope_mode": "exact_match",
            "must_not_expand_scope": False,
            "requirement_evidence": "在 08:00 到 17:00 期间禁止访问。",
            "required_match_dimensions": ["time_range"],
            "activation_requirements": [],
            "extracted_parameters": [
                {"key": "Time_Range_Name", "value": "time_deny"},
                {"key": "Time_Range_Value", "value": "08:00 to 17:00 daily"},
            ],
        },
        {
            "task_name": "Deny_Server1_For_Restricted_PCs",
            "module_type": "Security-Policy",
            "action_intent": "Deny restricted PCs from accessing Server1 during the restricted period.",
            "intent_type": "deny",
            "scope_mode": "exact_match",
            "must_not_expand_scope": True,
            "requirement_evidence": "在 08:00 到 17:00 期间禁止两台 PC 使用 Server1 提供的服务。",
            "required_match_dimensions": [
                "source_address",
                "destination_address",
                "service",
                "time_range",
            ],
            "activation_requirements": [],
            "extracted_parameters": [
                {"key": "Policy_Name", "value": "policy_sec_deny1"},
                {"key": "Source_Zone", "value": "trust"},
                {"key": "Destination_Zone", "value": "dmz"},
                {"key": "Source_Address_Set", "value": "server_deny"},
                {"key": "Destination_Address", "value": "10.2.0.10/32"},
                {"key": "Service", "value": "server1_port"},
                {"key": "Time_Range", "value": "time_deny"},
                {"key": "Action", "value": "deny"},
            ],
        },
        {
            "task_name": "Deny_Server2_For_Restricted_PCs",
            "module_type": "Security-Policy",
            "action_intent": "Deny restricted PCs from accessing Server2 during the restricted period.",
            "intent_type": "deny",
            "scope_mode": "exact_match",
            "must_not_expand_scope": True,
            "requirement_evidence": "在 08:00 到 17:00 期间禁止两台 PC 使用 Server2 提供的服务。",
            "required_match_dimensions": [
                "source_address",
                "destination_address",
                "service",
                "time_range",
            ],
            "activation_requirements": [],
            "extracted_parameters": [
                {"key": "Policy_Name", "value": "policy_sec_deny2"},
                {"key": "Source_Zone", "value": "trust"},
                {"key": "Destination_Zone", "value": "dmz"},
                {"key": "Source_Address_Set", "value": "server_deny"},
                {"key": "Destination_Address", "value": "10.2.0.11/32"},
                {"key": "Service", "value": "server2_port"},
                {"key": "Time_Range", "value": "time_deny"},
                {"key": "Action", "value": "deny"},
            ],
        },
        {
            "task_name": "Permit_Server1_For_Other_PCs",
            "module_type": "Security-Policy",
            "action_intent": "Allow other PCs to access Server1 service at any time.",
            "intent_type": "allow",
            "scope_mode": "complement_only",
            "must_not_expand_scope": True,
            "requirement_evidence": "其他 PC 在任何时间都可以访问这两台服务器提供的对应服务。",
            "required_match_dimensions": [
                "destination_address",
                "service",
            ],
            "activation_requirements": [],
            "extracted_parameters": [
                {"key": "Policy_Name", "value": "policy_sec_permit3"},
                {"key": "Source_Zone", "value": "trust"},
                {"key": "Destination_Zone", "value": "dmz"},
                {"key": "Destination_Address", "value": "10.2.0.10/32"},
                {"key": "Service", "value": "server1_port"},
                {"key": "Action", "value": "permit"},
            ],
        },
        {
            "task_name": "Permit_Server2_For_Other_PCs",
            "module_type": "Security-Policy",
            "action_intent": "Allow other PCs to access Server2 service at any time.",
            "intent_type": "allow",
            "scope_mode": "complement_only",
            "must_not_expand_scope": True,
            "requirement_evidence": "其他 PC 在任何时间都可以访问这两台服务器提供的对应服务。",
            "required_match_dimensions": [
                "destination_address",
                "service",
            ],
            "activation_requirements": [],
            "extracted_parameters": [
                {"key": "Policy_Name", "value": "policy_sec_permit4"},
                {"key": "Source_Zone", "value": "trust"},
                {"key": "Destination_Zone", "value": "dmz"},
                {"key": "Destination_Address", "value": "10.2.0.11/32"},
                {"key": "Service", "value": "server2_port"},
                {"key": "Action", "value": "permit"},
            ],
        },
    ],
}

IP_PORT_FINAL_CFG = dedent(
    """
    interface GE0/0/1
     ip address 10.2.0.1 255.255.255.0
    #
    interface GE0/0/2
     ip address 10.1.1.1 255.255.255.0
    #
    interface GE0/0/3
     ip address 10.2.1.1 255.255.255.0
    #
    firewall zone trust
     add interface GE0/0/2
     add interface GE0/0/3
    #
    firewall zone dmz
     add interface GE0/0/1
    #
    ip address-set server_deny type object
     address 0 10.1.1.2 mask 32
     address 1 10.2.1.2 mask 32
    #
    ip service-set server1_port type object
     service 0 protocol tcp source-port 0 to 65535 destination-port 8888
    #
    ip service-set server2_port type object
     service 0 protocol udp source-port 0 to 65535 destination-port 6666
    #
    time-range time_deny 08:00 to 17:00 daily
    #
    security-policy
     rule name policy_sec_deny1
      source-zone trust
      destination-zone dmz
      source-address address-set server_deny
      destination-address 10.2.0.10 mask 255.255.255.255
      service server1_port
      time-range time_deny
      action deny
    #
     rule name policy_sec_deny2
      source-zone trust
      destination-zone dmz
      source-address address-set server_deny
      destination-address 10.2.0.11 mask 255.255.255.255
      service server2_port
      time-range time_deny
      action deny
    #
     rule name policy_sec_permit3
      source-zone trust
      destination-zone dmz
      destination-address 10.2.0.10 mask 255.255.255.255
      service server1_port
      action permit
    #
     rule name policy_sec_permit4
      source-zone trust
      destination-zone dmz
      destination-address 10.2.0.11 mask 255.255.255.255
      service server2_port
      action permit
    """
).strip()

PARSER_FEW_SHOT_EXAMPLE = ParserFewShotExample(
    requirement_text=IP_PORT_REQUIREMENT_TEXT,
    structured_json=IP_PORT_STRUCTURED_JSON,
)

GENERATOR_FEW_SHOT_EXAMPLE = GeneratorFewShotExample(
    requirement_text=IP_PORT_REQUIREMENT_TEXT,
    structured_json=IP_PORT_STRUCTURED_JSON,
    final_cfg=IP_PORT_FINAL_CFG,
)
