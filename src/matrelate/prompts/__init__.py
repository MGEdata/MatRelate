from typing import Any, Dict, List, Optional
from .en.skeleton import get_prompt as get_skeleton_prompt_en
from .en.material import get_prompt as get_material_dimension_prompt_en
from .en.sample import get_prompt as get_sample_fact_prompt_en

# English skeleton check/correction
from .en.check import get_skeleton_check_prompt as _get_skeleton_check_prompt_en
from .en.correction import get_skeleton_correction_prompt as _get_skeleton_correction_prompt_en

# Chinese prompts
from .zh.skeleton import get_prompt as get_skeleton_prompt_zh
from .zh.material import get_prompt as get_material_dimension_prompt_zh
from .zh.sample import get_prompt as get_sample_fact_prompt_zh
from .zh.check import get_skeleton_check_prompt as _get_skeleton_check_prompt_zh
from .zh.correction import get_skeleton_correction_prompt as _get_skeleton_correction_prompt_zh


def get_skeleton_prompt(raw_text: str | None = None, lang: str = "en", sample_user_goal: Any = None, sample_direct_goal: Any = None, prompt_config=None):
    """Get skeleton extraction prompt in specified language."""
    if lang.lower() == "zh":
        return get_skeleton_prompt_zh(raw_text, sample_user_goal=sample_user_goal, sample_direct_goal=sample_direct_goal, prompt_config=prompt_config)
    return get_skeleton_prompt_en(raw_text, sample_user_goal=sample_user_goal, sample_direct_goal=sample_direct_goal, prompt_config=prompt_config)


def get_material_dimension_prompt(
    material_name: str,
    material_type: str,
    differentiation_factors: str,
    raw_text: str | None = None,
    lang: str = "en",
    material_user_goal: Any = None,
    material_direct_goal: Any = None,
    prompt_config=None,
):
    """Get material dimension extraction prompt in specified language."""
    if lang.lower() == "zh":
        return get_material_dimension_prompt_zh(material_name, material_type, differentiation_factors, raw_text, material_user_goal=material_user_goal, material_direct_goal=material_direct_goal, prompt_config=prompt_config)
    return get_material_dimension_prompt_en(material_name, material_type, differentiation_factors, raw_text, material_user_goal=material_user_goal, material_direct_goal=material_direct_goal, prompt_config=prompt_config)


def get_sample_fact_prompt(
    skeleton_item,
    raw_text: str | None = None,
    lang: str = "en",
    sample_user_goal: Any = None,
    sample_direct_goal: Any = None,
    prompt_config=None,
):
    """Get sample extraction prompt using the complete generic skeleton."""
    builder = get_sample_fact_prompt_zh if lang.lower() == "zh" else get_sample_fact_prompt_en
    return builder(skeleton_item, raw_text, sample_user_goal=sample_user_goal,
                   sample_direct_goal=sample_direct_goal, prompt_config=prompt_config)


def get_skeleton_check_prompt(
    skeleton_json: str,
    source_text: Optional[str] = None,
    diff_factors_example: str = "",
    skeleton_cot: str = "",
    lang: str = "en",
    sample_user_goal: Any = None,
    sample_direct_goal: Any = None,
    prompt_config=None,
) -> str:
    """Get skeleton check prompt in specified language."""
    if lang.lower() == "zh":
        return _get_skeleton_check_prompt_zh(
            skeleton_json, source_text, skeleton_cot, diff_factors_example, sample_user_goal=sample_user_goal, sample_direct_goal=sample_direct_goal, prompt_config=prompt_config
        )
    return _get_skeleton_check_prompt_en(
        skeleton_json, source_text, skeleton_cot, diff_factors_example, sample_user_goal=sample_user_goal, sample_direct_goal=sample_direct_goal, prompt_config=prompt_config
    )


def get_skeleton_correction_prompt(
    source_text: Optional[str] = None,
    false_items_data: Optional[List[Dict[str, Any]]] = None,
    problem_desc: str = "",
    skeleton_json: str = "",
    skeleton_cot: str = "",
    inspection_data: Optional[Dict[str, Any]] = None,
    lang: str = "en",
    prompt_config=None,
    sample_user_goal=None,
    sample_direct_goal=None,
) -> str:
    """Get skeleton correction prompt in specified language."""
    if lang.lower() == "zh":
        return _get_skeleton_correction_prompt_zh(
            skeleton_json, skeleton_cot, source_text, inspection_data or {}, "", lang,
            prompt_config=prompt_config, sample_user_goal=sample_user_goal, sample_direct_goal=sample_direct_goal,
        )
    return _get_skeleton_correction_prompt_en(
        skeleton_json, skeleton_cot, source_text, inspection_data or {}, "", lang,
        prompt_config=prompt_config, sample_user_goal=sample_user_goal, sample_direct_goal=sample_direct_goal,
    )


__all__ = [
    "get_skeleton_prompt",
    "get_material_dimension_prompt",
    "get_skeleton_check_prompt",
    "get_skeleton_correction_prompt",
    "get_sample_fact_prompt",
]
