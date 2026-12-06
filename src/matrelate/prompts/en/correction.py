"""Stable en correction entry point; edit the adjacent correction.md."""
from ..rendering import correction_prompt


def get_skeleton_correction_prompt(skeleton_json, COT="", source_text=None, inspection_data=None, diff_factors_example="", lang="en", prompt_config=None, sample_user_goal=None, sample_direct_goal=None):
    return correction_prompt(skeleton_json, COT, source_text, inspection_data, diff_factors_example, "en", prompt_config, sample_user_goal, sample_direct_goal)
