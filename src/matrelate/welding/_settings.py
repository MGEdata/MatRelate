"""Welding extraction targets and model temperatures."""

NODE_TEMPERATURES = {
    "extract_skeleton": 0.2,
    "check_skeleton": 0,
    "extract_global_dim": 0.05,
    "extract_fact_table": 1,
}

MATERIAL_USER_GOAL = [
    "hardness",
    "tensile strength",
    "yield strength",
    "elongation",
    "Charpy impact test temperature",
    "impact energy",
]

MATERIAL_DIRECT_GOAL = [
    # Targets here are extracted as a single field instead of name/value/unit.
    # "material notes",
]

SAMPLE_USER_GOAL = [
    "hardness",
    "stretching rate",
    "tensile strength",
    "yield strength",
    "elongation",
    "Charpy impact test temperature",
    "impact energy",
]

SAMPLE_DIRECT_GOAL = [
    # Targets here are extracted as a single field instead of name/value/unit.
    # "microstructure",
]
