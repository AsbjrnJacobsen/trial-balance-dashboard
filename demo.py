"""Demo: writes a made-up trial balance and runs the whole pipeline on it.

    python demo.py

The bike shop and all its figures are invented (see tools/sample_trial_balance.py).
"""

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent

for folder in (ROOT_DIR / "src", ROOT_DIR / "tools"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from main import run  # noqa: E402
from sample_trial_balance import write_grouped  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", default="output/demo", help="default: output/demo")
    args = parser.parse_args(argv)

    source = write_grouped(Path(args.output_dir) / "sample_trial_balance.xlsx")
    return run([str(source), "--output-dir", args.output_dir])


if __name__ == "__main__":
    sys.exit(main())
