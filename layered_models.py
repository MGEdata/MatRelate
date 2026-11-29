"""
Material Processing Data Extraction - Layered Async Workflow
English variable names and prompts
"""

from typing import Dict, Any, List, Optional, Literal, Union
from pydantic import BaseModel, Field, ConfigDict, TypeAdapter, create_model, field_validator, model_validator, model_serializer
import json
import re
from prompt_config import PromptConfig, resolve_prompt_config

# Global config
BaseModel.model_config = ConfigDict(
    arbitrary_types_allowed=True,
    validate_default=True,
    extra='ignore'
)

# ==================== Skeleton Table ====================

class MaterialReference(BaseModel):
    """Role is attached to a process input, not inferred again downstream."""
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1)
    role: str = Field(min_length=1)
    state: Optional[str] = Field(default="", description="Source-supported distinguishing state of the material/component at the specified stage, including processed or in-device states; preserve composition, treatment and reported amounts without inference")


class SkeletonItem(BaseModel):
    """Skeleton table - specimen list"""
    model_config = ConfigDict(extra="forbid")
    materials: List[MaterialReference] = Field(default_factory=list)
    processing_method: str = Field(default="None", description="Processing method for the current specimen")
    data_features: str = Field(default=..., description="Differentiation conditions")
    source_quote: List[str] = Field(default_factory=list, description="Source quote list")

class SkeletonItemHash(SkeletonItem):
    """Skeleton table - hash key"""
    specimen_id: str = Field(default=..., description="Specimen ID")
SkeletonTable = TypeAdapter(List[SkeletonItem])
SkeletonItemHashTable = TypeAdapter(List[SkeletonItemHash])


class FixedSkeletonOutput(SkeletonItem):
    """Live LLM output uses the fixed, scenario-neutral contract."""
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def remove_workflow_id(cls, value):
        # Inspectors/correctors may echo the program-assigned ID from their input.
        # It is not an editable/output field; workflow recomputes it after validation.
        if isinstance(value, dict) and "specimen_id" in value:
            return {key: item for key, item in value.items() if key != "specimen_id"}
        return value


def build_skeleton_output_pattern():
    """Generate one fixed blank template from the same BaseModel used by validation."""
    example = SkeletonItem.model_construct(data_features="").model_dump(mode="json")
    example["materials"] = [MaterialReference.model_construct(name="", role="").model_dump(mode="json")]
    return [example]


def create_skeleton_table(prompt_config=None):
    """Fixed fields/types; only the allowed material-role values vary by scenario."""
    config = resolve_prompt_config(prompt_config)
    role_type = Literal[tuple(role.key for role in config.material_roles)]
    material_model = create_model("ConfiguredMaterialReference", __base__=MaterialReference,
                                  role=(role_type, Field(...)))
    fields = {"materials": (List[material_model], Field(...))}
    for name, field in SkeletonItem.model_fields.items():
        if name == "materials":
            continue
        fields[name] = (field.annotation, Field(..., description=field.description))
    model = create_model("ConfiguredSkeletonItem", __base__=FixedSkeletonOutput, **fields)
    return TypeAdapter(List[model])

# ==================== skeleton check Table ====================
class SkeletonCheckItem(BaseModel):
    """Skeleton check table - check result"""
    check_passed: bool = Field(default=..., description="Check passed or not")
    problem_description: Optional[List[str]] = Field(default=None, description="Problem description if check failed")
    corrected_results: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Corrected results if check failed")
    false_results: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="False results if check failed")
    missing_items: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Items found in source but missing from skeleton data")
    missingitem_source: Optional[List[str]] = Field(default_factory=list, description="Source locations for missing items")
    duplicate_items: Optional[List[str]] = Field(default_factory=list, description="List of data_features values that appear to be duplicates")
    correction_summary: Optional[str] = Field(default=None, description="Summary of corrections made, including error types and source references")


def create_skeleton_check_model(prompt_config=None):
    table = create_skeleton_table(prompt_config)

    class ConfiguredSkeletonCheckItem(SkeletonCheckItem):
        @model_validator(mode="after")
        def validate_complete_entries(self):
            # false_results are deliberately not validated: they may contain malformed input.
            for field in ("corrected_results", "missing_items"):
                entries = getattr(self, field) or []
                table.validate_python(entries)
            return self

    return ConfiguredSkeletonCheckItem


# ==================== User Goal Schema Helpers ====================

def omit_empty_extraction_fields(value):
    """Remove missing extraction values recursively, retaining measured zero/False.

    Applied to extraction records, not workflow status/configuration or schemas.
    """
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            cleaned = omit_empty_extraction_fields(item)
            if cleaned is not None:
                result[key] = cleaned
        return result or None
    if isinstance(value, list):
        result = [cleaned for item in value
                  if (cleaned := omit_empty_extraction_fields(item)) is not None]
        return result or None
    if value is None or (isinstance(value, str) and
                         (not value.strip() or value.strip().lower() in {"null", "none"})):
        return None
    return value


class SparseExtractionRecord(BaseModel):
    """Keep validation defaults internally but omit absent fields in saved results."""

    @model_serializer(mode="wrap")
    def serialize_reported_fields(self, handler, info):
        data = handler(self)
        # Templates show all allowed keys; they are field catalogs, not results.
        if info.context and info.context.get("include_empty_template_fields"):
            return data
        return omit_empty_extraction_fields(data) or {}


class DynamicSampleFactBase(SparseExtractionRecord):
    """Common sample-fact fields; performance fields are added from sample_user_goal."""
    model_config = ConfigDict(extra='ignore')

    @field_validator("*", mode='before')
    @classmethod
    def _coerce_numbers_to_str(cls, v):
        if v is None:
            return None
        if isinstance(v, (list, dict)):
            return v
        return str(v)

    processing_params: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Ordered full fabrication history of this specimen, including source-supported upstream material preparation, intermediate treatments and final assembly. Each entry maps a step name to its parameters and a materials list of objects with name and optional role, state and specification for materials introduced, combined or treated in that step. Include role only when a configured role is supported, and state only when reported for that occurrence; label resulting states explicitly. Omit absent materials lists, role/state/specification keys and all other unreported fields rather than emitting null or empty containers. Allow the same material across steps; do not copy the complete specimen material list or final states into every step. Keep reported addition order and separate preparation branches without inventing their relative timing. Use optional materials[].specification strings for reported step-local amount and/or geometry, labeling amount versus diameter/thickness/etc. with values, units, ranges and qualifiers; do not calculate missing data or put feed amount in state; do not emit separate local size/amount keys; state identifies the stage. Use separate before/after material occurrences when both sizes are reported; do not overwrite input size with output size. Include explicitly labeled resulting materials where needed. Keep tool/mold dimensions as step parameters. No separate input/output dimension dictionaries or top-level size field. No step IDs, material IDs or dependency fields. Do not infer missing data or import other specimen branches.")
    test_method: Optional[str] = Field(default=None, description="Test method")
    test_target: Optional[str] = Field(default=None, description="Test target")
    performance_result_source: Optional[str] = Field(default=None, description="Source figure or table for performance results")


class DynamicSampleFactHashBase(DynamicSampleFactBase):
    """Common sample-fact fields plus specimen id."""
    specimen_id: str = Field(default=..., description="Specimen ID")


class DynamicDeepNestedResultBase(DynamicSampleFactHashBase):
    """Common final-result fields; performance fields are added from sample_user_goal."""
    model_config = ConfigDict(extra="forbid")
    materials: List[Dict[str, Any]] = Field(default_factory=list)
    material_entities: List[Dict[str, Any]] = Field(default_factory=list)
    source_quote: List[str] = Field(default_factory=list)
    data_features: Optional[str] = Field(default=None, description="Differentiation features list")
    processing_method: Optional[str] = Field(default=None, description="Processing method")


class ConstituentAmount(BaseModel):
    """A source-reported quantity and its denominator/reference system."""
    model_config = ConfigDict(extra="forbid")
    reported: str = Field(min_length=1, description="Original amount including units and qualifiers")
    quantity_type: Optional[str] = Field(default=None, description="For example mass_fraction, atomic_fraction or amount_concentration; omit if unspecified")
    basis: Optional[str] = Field(default=None, description="Source-supported reference, e.g. final electrolyte or dry coating mass; omit if unknown")


class MaterialConstituent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, description="Source formula, abbreviation or component name; do not decompose compounds into elements")
    role: Optional[str] = Field(default=None, description="Role within this material, e.g. active_phase, host_matrix, solvent, solute_salt, binder; omit if unknown")
    amount: Optional[ConstituentAmount] = None


class CompositionRatio(BaseModel):
    model_config = ConfigDict(extra="forbid")
    components: List[str] = Field(min_length=2, description="Constituent names in the same order as the reported ratio")
    reported: str = Field(min_length=1, description="Original ratio, e.g. 1:1 or 8:1:1; do not convert to fractions")
    basis: Optional[str] = Field(default=None, description="Source-reported basis, e.g. volume, mass or molar; omit if unknown")


class DynamicMaterialDimensionBase(SparseExtractionRecord):
    """Common material-entity fields; properties are added from material_user_goal."""
    model_config = ConfigDict(extra='ignore')

    @field_validator("*", mode='before')
    @classmethod
    def _coerce_numbers_to_str(cls, v):
        if v is None:
            return None
        if isinstance(v, (list, dict)):
            return v
        return str(v)

    material_name: Optional[str] = Field(default=None, description="Material name")
    material_type: Optional[str] = Field(default=None, description="Configured material role key")
    material_state: Optional[str] = Field(default=None, description="The specified material/component state, consistent with the skeleton reference; not restricted to the starting material")
    material_classes: List[str] = Field(default_factory=list, description="Source-supported material categories; multiple labels allowed, e.g. polymer and composite")
    structure_description: Optional[str] = Field(default=None, description="Source description of architecture; never infer coating/core-shell geometry from a name or @ alone")
    constituents: List[MaterialConstituent] = Field(default_factory=list, description="Components of the material/component in its specified state; exclude consumed precursors and components outside that entity")
    composition_ratios: List[CompositionRatio] = Field(default_factory=list, description="Explicit ratios among named constituents; preserve component order and basis")
    processing_method: Optional[str] = Field(default=None, description="Processing method used to produce the material/component's specified state")
    processing_params: Optional[List[Dict[str, Any]]] = Field(
        default_factory=list,
        description="Ordered processing steps used to produce the material/component's specified state. Each entry maps a step name to its parameters and a materials list of objects with name and optional role, state and specification for participating materials/precursors/intermediates. Include role only when a configured role is supported, and state only when reported at that step, explicitly labeling a resulting state. Omit absent materials lists, role/state/specification keys and all other unreported fields rather than emitting null or empty containers. Materials may recur across steps; do not apply the final target state to earlier inputs. Preserve reported addition order and separate preparation branches without inventing their relative timing. Use optional materials[].specification strings for reported step-local amount and/or geometry, labeling amount versus diameter/thickness/etc. with values, units, ranges and qualifiers; do not calculate missing data or put feed amount in state; do not emit separate local size/amount keys; state identifies the stage. Use separate before/after material occurrences when both sizes are reported, explicitly labeling resulting materials; do not overwrite input size with output size. Keep tool/mold dimensions as step parameters. No separate input/output dimension dictionaries or top-level size field. Do not infer missing data or add step IDs, material IDs or dependency fields.",
    )
    material_size: Optional[str] = Field(default=None, description="Material size")

    @model_validator(mode="before")
    @classmethod
    def reject_obsolete_composition_fields(cls, value):
        if isinstance(value, dict) and {"chemical_composition", "composition_unit"}.intersection(value):
            raise ValueError("Use constituents with amount.reported/quantity_type/basis and composition_ratios instead of chemical_composition/composition_unit")
        return value

    @model_validator(mode="after")
    def validate_ratio_components(self):
        names = {item.name for item in self.constituents}
        for ratio in self.composition_ratios:
            if len(set(ratio.components)) != len(ratio.components):
                raise ValueError("A composition ratio must name distinct components")
            if not set(ratio.components).issubset(names):
                raise ValueError("Every composition ratio component must match a constituent name")
        return self


class DynamicMaterialDimensionHashBase(DynamicMaterialDimensionBase):
    """Common material-entity fields plus stable entity and specimen IDs."""
    entity_id: str = Field(default=..., description="Identity of a material name, role and specified state")
    specimen_id: str = Field(default=..., description="Specimen ID")


DEFAULT_USER_GOALS = [
    {"key": "hardness", "label": "hardness"},
    {"key": "stretching_rate", "label": "stretching rate"},
    {"key": "tensile_strength", "label": "tensile strength"},
    {"key": "yield_strength", "label": "yield strength"},
    {"key": "elongation", "label": "elongation"},
    {"key": "reduction_of_area", "label": "reduction of area"},
    {"key": "Charpy_impact_test_temperature", "label": "Charpy impact test temperature"},
    {"key": "impact_energy", "label": "impact energy"},
]

DEFAULT_SAMPLE_USER_GOALS = DEFAULT_USER_GOALS

DEFAULT_MATERIAL_USER_GOALS = [
    {"key": "tensile_strength", "label": "tensile strength"},
    {"key": "yield_strength", "label": "yield strength"},
    {"key": "elongation", "label": "elongation"},
]

USER_GOAL_ALIASES = {
    "hardness": "hardness",
    "硬度": "hardness",
    "stretching rate": "stretching_rate",
    "strain rate": "stretching_rate",
    "拉伸速率": "stretching_rate",
    "应变速率": "stretching_rate",
    "tensile strength": "tensile_strength",
    "ultimate tensile strength": "tensile_strength",
    "抗拉强度": "tensile_strength",
    "屈服强度": "yield_strength",
    "yield strength": "yield_strength",
    "elongation": "elongation",
    "延伸率": "elongation",
    "伸长率": "elongation",
    "reduction of area": "reduction_of_area",
    "断面收缩率": "reduction_of_area",
    "charpy impact test temperature": "Charpy_impact_test_temperature",
    "impact test temperature": "Charpy_impact_test_temperature",
    "冲击试验温度": "Charpy_impact_test_temperature",
    "impact energy": "impact_energy",
    "冲击功": "impact_energy",
    "冲击能量": "impact_energy",
    "cotd": "COTD",
    "ctod": "COTD",
    "fracture toughness": "fracture_toughness",
    "断裂韧性": "fracture_toughness",
}


def _safe_goal_key(value: Any) -> str:
    key = str(value or "").strip()
    key = re.sub(r"\s+", "_", key)
    key = re.sub(r"[^0-9A-Za-z_\u4e00-\u9fff]", "_", key)
    key = re.sub(r"_+", "_", key).strip("_")
    if not key:
        key = "custom_goal"
    if key[0].isdigit():
        key = f"goal_{key}"
    return key


def _goal_key_from_text(value: Any) -> str:
    text = str(value or "").strip()
    normalized = re.sub(r"[_\-]+", " ", text).lower()
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return USER_GOAL_ALIASES.get(normalized, _safe_goal_key(text))


def normalize_goal_items(goal_items: Any = None, default_goals: Optional[List[Dict[str, str]]] = None) -> List[Dict[str, str]]:
    """Normalize simple strings or dicts into [{'key': field_prefix, 'label': display_name}, ...]."""
    fallback_goals = default_goals or DEFAULT_SAMPLE_USER_GOALS
    if goal_items is None:
        return [dict(item) for item in fallback_goals]

    if isinstance(goal_items, str):
        raw_items = [item.strip() for item in re.split(r"[,;，；\n]+", goal_items) if item.strip()]
    elif isinstance(goal_items, (list, tuple)):
        raw_items = list(goal_items)
    else:
        raw_items = [goal_items]

    goals: List[Dict[str, str]] = []
    seen = set()
    for item in raw_items:
        if isinstance(item, dict):
            raw_key = item.get("key") or item.get("field") or item.get("name") or item.get("label") or item.get("goal")
            label = str(item.get("label") or item.get("name") or item.get("goal") or raw_key or "").strip()
            if not raw_key and not label:
                continue
            key = _goal_key_from_text(raw_key)
        else:
            raw_key = item
            label = str(item).strip()
            if not label:
                continue
            key = _goal_key_from_text(raw_key)

        if key in seen:
            continue
        seen.add(key)
        goal = {"key": key, "label": label or key}
        if isinstance(item, dict) and item.get("description"):
            goal["description"] = str(item["description"])
        goals.append(goal)

    return goals


def normalize_direct_goal_items(goal_items: Any = None) -> List[Dict[str, str]]:
    """Normalize direct extraction targets without applying default goals."""
    if not goal_items:
        return []
    if isinstance(goal_items, str):
        raw_items = [item.strip() for item in re.split(r"[,;，；\n]+", goal_items) if item.strip()]
    elif isinstance(goal_items, (list, tuple)):
        raw_items = list(goal_items)
    else:
        raw_items = [goal_items]

    goals: List[Dict[str, str]] = []
    seen = set()
    for item in raw_items:
        if isinstance(item, dict):
            raw_key = item.get("key") or item.get("field") or item.get("name") or item.get("label") or item.get("goal")
            label = str(item.get("label") or item.get("name") or item.get("goal") or raw_key or "").strip()
        else:
            raw_key = item
            label = str(item).strip()
        key = _goal_key_from_text(raw_key)
        if key in seen:
            continue
        seen.add(key)
        goal = {"key": key, "label": label or key}
        if isinstance(item, dict) and item.get("description"):
            goal["description"] = str(item["description"])
        goals.append(goal)
    return goals


def normalize_sample_user_goals(sample_user_goal: Any = None) -> List[Dict[str, str]]:
    """Normalize sample-fact extraction targets."""
    return normalize_goal_items(sample_user_goal, DEFAULT_SAMPLE_USER_GOALS)


def normalize_material_user_goals(material_user_goal: Any = None) -> List[Dict[str, str]]:
    """Normalize material-entity extraction targets."""
    return normalize_goal_items(material_user_goal, DEFAULT_MATERIAL_USER_GOALS)


def build_sample_user_goal_output_pattern(sample_user_goal: Any = None, sample_direct_goal: Any = None) -> Dict[str, Any]:
    """Build the sample-fact output template with structured and direct target fields."""
    output_pattern = DynamicSampleFactBase().model_dump(mode="json", context={"include_empty_template_fields": True})
    for goal in normalize_sample_user_goals(sample_user_goal):
        key = goal["key"]
        output_pattern[f"{key}_name"] = ""
        output_pattern[f"{key}_value"] = ""
        output_pattern[f"{key}_unit"] = ""
    for goal in normalize_direct_goal_items(sample_direct_goal):
        output_pattern[goal["key"]] = ""
    return output_pattern


def build_material_dimension_output_pattern(material_user_goal: Any = None, material_direct_goal: Any = None) -> Dict[str, Any]:
    """Build material-dimension output template with structured and direct target fields."""
    output_pattern = DynamicMaterialDimensionBase().model_dump(mode="json", context={"include_empty_template_fields": True})
    # Show nested keys even when a scenario has no few-shot examples configured.
    output_pattern["constituents"] = [MaterialConstituent.model_construct(
        name="", amount=ConstituentAmount.model_construct(reported="")
    ).model_dump(mode="json")]
    output_pattern["composition_ratios"] = [CompositionRatio.model_construct(
        components=["", ""], reported=""
    ).model_dump(mode="json")]
    for goal in normalize_material_user_goals(material_user_goal):
        key = goal["key"]
        output_pattern[f"{key}_name"] = ""
        output_pattern[f"{key}_value"] = ""
        output_pattern[f"{key}_unit"] = ""
    for goal in normalize_direct_goal_items(material_direct_goal):
        output_pattern[goal["key"]] = ""
    return output_pattern


def get_sample_user_goal_field_names(sample_user_goal: Any = None, sample_direct_goal: Any = None) -> List[str]:
    """Return dynamic field names derived from user goals."""
    field_names: List[str] = []
    for goal in normalize_sample_user_goals(sample_user_goal):
        key = goal["key"]
        field_names.extend([f"{key}_name", f"{key}_value", f"{key}_unit"])
    field_names.extend(goal["key"] for goal in normalize_direct_goal_items(sample_direct_goal))
    return field_names


def get_material_user_goal_field_names(material_user_goal: Any = None, material_direct_goal: Any = None) -> List[str]:
    """Return dynamic material-entity field names derived from material_user_goal."""
    field_names: List[str] = []
    for goal in normalize_material_user_goals(material_user_goal):
        key = goal["key"]
        field_names.extend([f"{key}_name", f"{key}_value", f"{key}_unit"])
    field_names.extend(goal["key"] for goal in normalize_direct_goal_items(material_direct_goal))
    return field_names


def format_sample_user_goal_list(sample_user_goal: Any = None) -> str:
    """Human-readable sample goal list for prompts."""
    return ", ".join(_format_goal(goal) for goal in normalize_sample_user_goals(sample_user_goal))


def format_material_user_goal_list(material_user_goal: Any = None) -> str:
    """Human-readable material goal list for prompts."""
    return ", ".join(_format_goal(goal) for goal in normalize_material_user_goals(material_user_goal))


def format_direct_goal_list(direct_goal: Any = None) -> str:
    """Human-readable direct goal list for prompts."""
    return ", ".join(_format_goal(goal) for goal in normalize_direct_goal_items(direct_goal))


def _format_goal(goal):
    text = f"{goal['label']} [key={goal['key']}]"
    return f"{text}: {goal['description']}" if goal.get("description") else text


def _goal_model_fields(
    goal_items: Any = None,
    default_goals: Optional[List[Dict[str, str]]] = None,
    direct_goal_items: Any = None,
) -> Dict[str, tuple]:
    fields = {}
    for goal in normalize_goal_items(goal_items, default_goals):
        key = goal["key"]
        for field_name in (f"{key}_name", f"{key}_value", f"{key}_unit"):
            fields[field_name] = (Optional[str], Field(default=None, description=_format_goal(goal)))
    for goal in normalize_direct_goal_items(direct_goal_items):
        fields[goal["key"]] = (Optional[str], Field(default=None, description=_format_goal(goal)))
    return fields


def create_sample_fact_item_model(sample_user_goal: Any = None, include_specimen_id: bool = False, sample_direct_goal: Any = None):
    """Create a Pydantic model whose performance fields come only from sample_user_goal."""
    if include_specimen_id:
        base_model = DynamicSampleFactHashBase
        model_name = "DynamicSampleFactItemHash"
    else:
        base_model = DynamicSampleFactBase
        model_name = "DynamicSampleFactItem"
    return create_model(model_name, __base__=base_model, **_goal_model_fields(sample_user_goal, DEFAULT_SAMPLE_USER_GOALS, sample_direct_goal))


def create_deep_result_item_model(sample_user_goal: Any = None, sample_direct_goal: Any = None):
    """Create a DeepNestedResultItem-compatible model for the requested goals."""
    return create_model("DynamicDeepNestedResultItem", __base__=DynamicDeepNestedResultBase, **_goal_model_fields(sample_user_goal, DEFAULT_SAMPLE_USER_GOALS, sample_direct_goal))


def create_material_dimension_item_model(material_user_goal: Any = None, include_specimen_id: bool = False, material_direct_goal: Any = None, prompt_config=None):
    """Create a material-dimension model whose property fields come from material_user_goal."""
    if include_specimen_id:
        base_model = DynamicMaterialDimensionHashBase
        model_name = "DynamicMaterialDimensionItemHash"
    else:
        base_model = DynamicMaterialDimensionBase
        model_name = "DynamicMaterialDimensionItem"
    fields = _goal_model_fields(material_user_goal, DEFAULT_MATERIAL_USER_GOALS, material_direct_goal)
    if prompt_config is not None:
        roles = resolve_prompt_config(prompt_config).material_roles
        fields["material_type"] = (Optional[Literal[tuple(r.key for r in roles)]], Field(default=None))
    return create_model(model_name, __base__=base_model, **fields)

# Default dynamic model aliases. For custom targets, use the create_*_item_model(...)
# factory functions with material_user_goal or sample_user_goal.
MaterialDimensionItem = create_material_dimension_item_model()
MaterialDimensionItemHash = create_material_dimension_item_model(include_specimen_id=True)
SampleFactItem = create_sample_fact_item_model()
SampleFactItemHash = create_sample_fact_item_model(include_specimen_id=True)
DeepNestedResultItem = create_deep_result_item_model()

MaterialDimensionTable = TypeAdapter(List[MaterialDimensionItem])
SampleFactTable = TypeAdapter(List[SampleFactItem])
DeepNestedResult = TypeAdapter(List[DeepNestedResultItem])

# ==================== Workflow State ====================

class ExtractionWorkflowState(BaseModel):
    """Layered async workflow state - 适配 TypeAdapter 后的状态类"""
    # 允许任意类型（因为 TypeAdapter 实例本身不是基本类型）
    model_config = ConfigDict(arbitrary_types_allowed=True)

    # Input
    raw_text: Union[str, List[str]] = Field(
        default=...,
        description="Raw input source. Plain text for text workflows, or a list of base64-encoded page images for PDF workflows.",
    )

    # Language setting
    lang: str = Field(default="en", description="Language for prompts: 'en' or 'zh'")
    prompt_config: PromptConfig = Field(default_factory=PromptConfig)
    material_user_goal: Any = Field(
        default=None,
        description="Structured material-entity extraction targets. Each goal becomes <goal>_name/value/unit fields.",
    )
    material_direct_goal: Any = Field(
        default=None,
        description="Direct material-entity extraction targets. Each goal becomes one field exactly.",
    )
    sample_user_goal: Any = Field(
        default=None,
        description="Structured sample-fact extraction targets. Each goal becomes <goal>_name/value/unit fields.",
    )
    sample_direct_goal: Any = Field(
        default=None,
        description="Direct sample-fact extraction targets. Each goal becomes one field exactly.",
    )

    # Intermediate results 
    # 注意：这里直接使用 List[ItemModel]，因为 TypeAdapter 校验后的产物就是列表
    skeleton: List[SkeletonItemHash] = Field(default_factory=list, description="Skeleton data list")
    skeleton_cot: Optional[str] = Field(default=None, description="Skeleton COT content")
    
    material_dimensions: List[Dict[str, Any]] = Field(default_factory=list, description="Material entities with configured roles and specified states")
    
    sample_facts: List[Dict[str, Any]] = Field(default_factory=list, description="Sample fact data list")


    # Final result
    final_result: List[Dict[str, Any]] = Field(default_factory=list, description="Deep nested final result list")

    # Metadata
    error_message: Optional[str] = Field(default=None, description="Error message")
    extraction_completed: bool = Field(default=False, description="Whether extraction completed")

# Export all models
__all__ = [
    "ConstituentAmount",
    "MaterialConstituent",
    "CompositionRatio",
    "SkeletonTable",
    "SkeletonItem",
    "MaterialDimensionItem",
    "MaterialDimensionItemHash",
    "MaterialDimensionTable",
    "SampleFactTable",
    "SampleFactItem",
    "SampleFactItemHash",
    "DeepNestedResult",
    "DeepNestedResultItem",
    "ExtractionWorkflowState",
    "build_sample_user_goal_output_pattern",
    "build_material_dimension_output_pattern",
    "create_sample_fact_item_model",
    "create_material_dimension_item_model",
    "create_deep_result_item_model",
    "normalize_goal_items",
    "normalize_direct_goal_items",
    "normalize_sample_user_goals",
    "normalize_material_user_goals",
    "get_sample_user_goal_field_names",
    "get_material_user_goal_field_names",
    "format_sample_user_goal_list",
    "format_material_user_goal_list",
    "format_direct_goal_list",
]
