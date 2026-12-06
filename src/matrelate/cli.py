"""MatRelate command-line interface."""

import argparse
from pathlib import Path
import sys

from . import extract, validate_scene
from ._providers import PROVIDERS
from .api import SCENE_DIRECTORIES
from .parser import collect_input_files


def main(argv=None):
    parser = argparse.ArgumentParser(prog="matrelate")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("extract", help="Extract data from papers in an input folder.")
    run.add_argument("--scene", required=True, choices=SCENE_DIRECTORIES)
    run.add_argument("--input-dir", type=Path)
    run.add_argument("--output-dir", type=Path)
    run.add_argument("--provider", choices=PROVIDERS, default="qwen")
    run.add_argument("--validate-only", action="store_true", help="Check prompt assets without calling a model.")
    args = parser.parse_args(argv)

    try:
        validate_scene(args.scene)
    except ValueError as exc:
        run.error(str(exc))
    if args.validate_only:
        print(f"Validated {args.scene} prompt configuration.")
        return 0
    if args.scene == "weld" and args.provider != "qwen":
        run.error("The welding command uses the Qwen adapter.")
    directory = SCENE_DIRECTORIES[args.scene]
    input_dir = args.input_dir or Path("input") / directory
    output_dir = args.output_dir or Path("results") / directory
    if not input_dir.is_dir():
        run.error(f"Input folder does not exist: {input_dir}")
    paths = collect_input_files(input_dir)
    if not paths:
        run.error(f"No supported documents found in {input_dir}")
    failures = 0
    for path in paths:
        try:
            result = extract(path, scene=args.scene, output_dir=output_dir, provider=args.provider)
        except FileExistsError as exc:
            print(f"Skipped {path.name}: {exc}")
        except Exception as exc:
            failures += 1
            print(f"{path.name}: {exc}", file=sys.stderr)
        else:
            if result.state.error_message:
                failures += 1
                print(f"{path.name}: {result.state.error_message}", file=sys.stderr)
            else:
                print(f"{result.document_id}: {len(result.records)} records. Output: {result.output_dir}")
    return int(failures > 0)
