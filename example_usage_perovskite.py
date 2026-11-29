"""Run perovskite solar-cell extraction with the shared workflow.

    python example_usage_perovskite.py --validate-only
    python example_usage_perovskite.py
    python example_usage_perovskite.py --input-dir D:/papers --output-dir D:/results

Model/provider credentials and per-node settings are reused from example_usage_battery.py.
Scene, roles, targets and examples come from the perovskite example_config.py.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parent
CONFIG_FILE = ROOT / "prompts" / "perovskite AND fabricat AND solar cell" / "example_config.py"
INPUT_DIR = Path(__file__).resolve().parent / "input/perovskite"
OUTPUT_DIR = Path(__file__).resolve().parent / "results/perovskite"
CONFIG_KEYS = (
    "EXAMPLE_FOLDER", "MATERIAL_PROCESS_SCENE", "MATERIAL_ROLES", "DOMAIN_DEFINITIONS",
    "PROMPT_CONFIG", "MATERIAL_USER_GOAL", "MATERIAL_DIRECT_GOAL",
    "SAMPLE_USER_GOAL", "SAMPLE_DIRECT_GOAL",
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=INPUT_DIR)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--log-dir", type=Path, default=None)
    parser.add_argument("--validate-only", action="store_true",
                        help="Validate scene and prompt assets without model calls or output writes.")
    args = parser.parse_args(argv)
    settings = runpy.run_path(str(CONFIG_FILE))
    from prompts.rendering import validate_prompt_assets
    validate_prompt_assets(
        settings["PROMPT_CONFIG"], settings["SAMPLE_USER_GOAL"],
        settings["SAMPLE_DIRECT_GOAL"], settings["MATERIAL_USER_GOAL"],
        settings["MATERIAL_DIRECT_GOAL"],
    )
    if args.validate_only:
        print(f"PASS: perovskite configuration and prompt assets: {CONFIG_FILE}")
        print("No model calls or output writes.")
        return
    if not args.input_dir.is_dir():
        parser.error(f"Input directory does not exist: {args.input_dir}")
    # Import only after validation; shared runner initializes logging in main().
    import example_usage_battery as runner
    for key in CONFIG_KEYS:
        setattr(runner, key, settings[key])
    runner.INPUT_DIR = args.input_dir.resolve()
    runner.OUTPUT_DIR = args.output_dir.resolve()
    runner.LOG_DIR = (args.log_dir or runner.OUTPUT_DIR / "log").resolve()
    print(f"Scene: {runner.MATERIAL_PROCESS_SCENE}")
    print(f"Input directory: {runner.INPUT_DIR}")
    print(f"Output directory: {runner.OUTPUT_DIR}")
    runner.main()


if __name__ == "__main__":
    main()
