"""Stable entry point for the file-backed sample prompt."""
from ..rendering import sample_prompt


def get_prompt(skeleton_item, raw_text=None, sample_user_goal=None, sample_direct_goal=None, prompt_config=None):
    return sample_prompt(skeleton_item, raw_text, sample_user_goal, sample_direct_goal, prompt_config, lang="zh")
