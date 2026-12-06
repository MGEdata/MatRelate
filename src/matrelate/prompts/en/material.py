"""Stable en material prompt entry point; edit the adjacent material.md."""
from ..rendering import material_prompt


def get_prompt(material_name, material_type, distinguishing_factor, raw_text=None, material_user_goal=None, material_direct_goal=None, prompt_config=None):
    return material_prompt(material_name, material_type, distinguishing_factor, raw_text, material_user_goal, material_direct_goal, prompt_config, lang="en")
