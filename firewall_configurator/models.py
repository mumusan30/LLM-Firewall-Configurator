from typing import Literal

from pydantic import BaseModel, Field


IntentType = Literal[
    "allow",
    "deny",
    "inspect",
    "protect",
    "translate",
    "rate_limit",
    "object_create",
    "feature_enable",
    "baseline_setup",
]
ScopeMode = Literal["exact_match", "complement_only", "explicit_any"]
ReviewSeverity = Literal["info", "low", "medium", "high", "critical"]


class KV(BaseModel):
    """Standard key-value parameter item."""

    key: str = Field(
        description="Parameter name, for example Server_IP, Destination_Port, or Source_Subnet."
    )
    value: str = Field(
        description="Parameter value, for example 10.2.0.10, TCP 8888, or 10.1.1.2."
    )


class InterfaceMapping(BaseModel):
    """Binding between a single interface, its IP address, and a security zone."""

    zone_name: str = Field(
        description=(
            "Security zone name such as DMZ, Trust, or Untrust. If multiple interfaces "
            "belong to the same zone, repeat the same zone_name across multiple records."
        )
    )
    interface_name: str = Field(
        description="Single interface name such as GE0/0/1 or interface1."
    )
    ip_address: str = Field(
        description="Interface IP and prefix, for example 10.2.0.1 24."
    )


class GlobalBlueprint(BaseModel):
    """Global topology and core asset inventory extracted from the requirement."""

    zone_interface_mapping: list[InterfaceMapping] = Field(
        default_factory=list,
        description="Explicit bindings between interfaces, IP addresses, and security zones.",
    )
    core_assets: list[KV] = Field(
        default_factory=list,
        description="Core business assets and addresses, for example key=Server1, value=10.2.0.10.",
    )
    user_groups: list[KV] = Field(
        default_factory=list,
        description="User groups or endpoint groups and their addresses.",
    )


class ConfigTask(BaseModel):
    """Atomic configuration task with explicit requirement-boundary metadata."""

    task_name: str = Field(
        description="Short task name that identifies the business step."
    )
    module_type: str = Field(
        description="Functional area, for example Security-Policy, IPS, URL-Filter, NAT, or Object-Management."
    )
    action_intent: str = Field(
        description="Human-readable description of what this task is intended to achieve."
    )
    intent_type: IntentType = Field(
        description=(
            "Intent classification. Use allow or deny for traffic decisions, inspect or protect "
            "for content security and threat detection, rate_limit for throttling, object_create "
            "for reusable objects, feature_enable for feature activation, and baseline_setup "
            "for topology or foundational setup."
        )
    )
    scope_mode: ScopeMode = Field(
        description=(
            "Scope interpretation. exact_match means preserve all stated constraints exactly. "
            "complement_only means the task applies only to the remaining traffic inside an "
            "already defined business scope. explicit_any is allowed only when the source "
            "requirement explicitly authorizes any traffic or any service."
        )
    )
    must_not_expand_scope: bool = Field(
        description=(
            "Set to true when the generated configuration must not widen the match scope beyond "
            "the source requirement."
        )
    )
    requirement_evidence: str = Field(
        description=(
            "Short excerpt or normalized restatement from the original requirement that justifies this task."
        )
    )
    required_match_dimensions: list[str] = Field(
        default_factory=list,
        description=(
            "Required matching dimensions that must be preserved during generation, such as "
            "source_address, destination_address, service, application, time_range, url_category, or profile."
        ),
    )
    activation_requirements: list[str] = Field(
        default_factory=list,
        description=(
            "Activation or prerequisite actions required by this task, such as engine configuration commit "
            "or bypass mode prerequisites."
        ),
    )
    extracted_parameters: list[KV] = Field(
        default_factory=list,
        description="Concrete parameters extracted from the requirement for this task.",
    )


class DynamicNetworkRequirement(BaseModel):
    """Structured representation of the full network requirement."""

    device_type: str = Field(
        default="huawei_usg6000f",
        description=(
            "Device type copied from the pipeline input. Do not infer or rewrite it from the "
            "requirement text."
        ),
    )
    global_blueprint: GlobalBlueprint = Field(
        description="Global view of topology, interfaces, zones, and assets."
    )
    global_dependencies: list[str] = Field(
        default_factory=list,
        description="Global prerequisites or capabilities that must be enabled first.",
    )
    execution_steps: list[ConfigTask] = Field(
        default_factory=list,
        description="Ordered list of atomic configuration tasks.",
    )


class ReviewFinding(BaseModel):
    """A missing or risky item found during configuration review."""

    category: str = Field(
        description=(
            "Finding category, for example destination_nat, source_nat, "
            "engine_commit, encrypted_dns_bypass, policy_profile_binding, "
            "routing_prerequisite, or no_issue."
        )
    )
    severity: ReviewSeverity = Field(
        description="Risk level if the finding is not repaired."
    )
    description: str = Field(
        description="What is missing or risky in the initial configuration."
    )
    evidence: str = Field(
        description=(
            "Requirement text, JSON item, or generated config line that supports "
            "this finding. Use a concise restatement if the source is implicit."
        )
    )
    missing_parameters: list[str] = Field(
        default_factory=list,
        description=(
            "Parameters required for a precise repair but absent from the actual "
            "requirement, such as SIP_Server_Public_IP or NAT_Address_Pool."
        ),
    )
    uses_placeholder: bool = Field(
        default=False,
        description="Whether the repair must use one or more <...> placeholders.",
    )


class RepairAction(BaseModel):
    """A concrete repair applied to the final configuration."""

    action_name: str = Field(
        description="Short repair action name."
    )
    module_type: str = Field(
        description="Configuration module affected by the repair."
    )
    rationale: str = Field(
        description="Why this repair is required for business connectivity or feature effectiveness."
    )
    commands_added: list[str] = Field(
        default_factory=list,
        description="Important command lines added or minimally changed by the repair.",
    )
    uses_placeholder: bool = Field(
        default=False,
        description="Whether the repair action added placeholder values.",
    )


class FirewallConfigReviewResult(BaseModel):
    """Structured review output with a complete repaired configuration."""

    review_status: Literal["passed", "repaired", "needs_manual_input"] = Field(
        description=(
            "passed means no repair was needed, repaired means the final config was "
            "automatically updated, and needs_manual_input means placeholders remain."
        )
    )
    findings: list[ReviewFinding] = Field(
        default_factory=list,
        description="Missing implicit business requirements or risks found in the initial config.",
    )
    repair_actions: list[RepairAction] = Field(
        default_factory=list,
        description="Automatic repairs applied to produce repaired_config.",
    )
    repaired_config: str = Field(
        description=(
            "The complete final configuration after repair. Return the full config, "
            "not a diff, and do not wrap it in markdown fences."
        )
    )
