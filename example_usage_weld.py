"""Run the bundled welding extraction on papers in input/welding/."""

import argparse
from pathlib import Path
import subprocess
import sys


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    project_root = Path(__file__).resolve().parent
    welding_script = project_root / "weldminer" / "example_usage.py"
    return subprocess.run([sys.executable, str(welding_script)], cwd=project_root, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
