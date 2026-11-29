"""Generic extraction example. Fill in the scene and target lists before running."""

from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MATERIAL_PROCESS_SCENE = ""
DOMAIN_DEFINITIONS = ""
EXAMPLE_FOLDER = None  # Optional folder name under prompts/.
MATERIAL_ROLES = []  # Optional. An empty list uses the default input_material role.

# Quantitative targets use key, label, and description.
MATERIAL_USER_GOAL = []
SAMPLE_USER_GOAL = []

# Direct targets are extracted into a single field.
MATERIAL_DIRECT_GOAL = []
SAMPLE_DIRECT_GOAL = []


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "input/custom")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results/custom")
    parser.add_argument("--validate-only", action="store_true", help="Check the configured prompts without calling a model.")
    args = parser.parse_args(argv)

    if not MATERIAL_PROCESS_SCENE.strip():
        parser.error("Fill in MATERIAL_PROCESS_SCENE in example_usage.py.")
    if not any((MATERIAL_USER_GOAL, SAMPLE_USER_GOAL, MATERIAL_DIRECT_GOAL, SAMPLE_DIRECT_GOAL)):
        parser.error("Configure at least one material or specimen extraction target in example_usage.py.")

    from prompt_config import PromptConfig
    from prompts.rendering import validate_prompt_assets

    role_settings = {"material_roles": MATERIAL_ROLES} if MATERIAL_ROLES else {}
    config = PromptConfig(
        scene=MATERIAL_PROCESS_SCENE,
        domain_definitions=DOMAIN_DEFINITIONS,
        examples_dir=EXAMPLE_FOLDER,
        **role_settings,
    )
    validate_prompt_assets(
        config, SAMPLE_USER_GOAL, SAMPLE_DIRECT_GOAL, MATERIAL_USER_GOAL, MATERIAL_DIRECT_GOAL,
    )
    if args.validate_only:
        print("Generic scene configuration and prompt assets validated.")
        return
    if not args.input_dir.is_dir():
        parser.error(f"Input directory does not exist: {args.input_dir}")

    import example_usage_battery as runner

    runner.PROMPT_CONFIG = config
    runner.MATERIAL_PROCESS_SCENE = MATERIAL_PROCESS_SCENE
    runner.MATERIAL_ROLES = config.material_roles
    runner.DOMAIN_DEFINITIONS = DOMAIN_DEFINITIONS
    runner.EXAMPLE_FOLDER = EXAMPLE_FOLDER
    runner.MATERIAL_USER_GOAL = MATERIAL_USER_GOAL
    runner.MATERIAL_DIRECT_GOAL = MATERIAL_DIRECT_GOAL
    runner.SAMPLE_USER_GOAL = SAMPLE_USER_GOAL
    runner.SAMPLE_DIRECT_GOAL = SAMPLE_DIRECT_GOAL
    runner.INPUT_DIR = args.input_dir.resolve()
    runner.OUTPUT_DIR = args.output_dir.resolve()
    runner.LOG_DIR = runner.OUTPUT_DIR / "log"
    runner.main()


if __name__ == "__main__":
    main()
