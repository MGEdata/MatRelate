"""Stable en skeleton prompt entry point; edit the adjacent skeleton.md."""
from ..rendering import skeleton_prompt


def get_prompt(raw_text=None, sample_user_goal=None, sample_direct_goal=None, prompt_config=None):
    return skeleton_prompt(raw_text, sample_user_goal, sample_direct_goal, prompt_config, lang="en")
