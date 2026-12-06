"""Stable en inspector entry point; edit the adjacent check.md."""
from ..rendering import check_prompt


def get_skeleton_check_prompt(skeleton_json, source_text=None, COT="", diff_factors_example="", sample_user_goal=None, sample_direct_goal=None, prompt_config=None):
    return check_prompt(skeleton_json, source_text, COT, diff_factors_example, sample_user_goal, sample_direct_goal, prompt_config, lang="en")


def get_prompt(skeleton_json, raw_text=None, COT="", prompt_config=None):
    return get_skeleton_check_prompt(skeleton_json, raw_text, COT, prompt_config=prompt_config)
