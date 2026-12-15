"""Read-only Git and local checkpoint checks. Requires only Git and Python 3.11+."""

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

import assess

ROOT = Path(__file__).resolve().parents[1]
COLLECTION = "CM_Vertebrate_Paleontology"
SOURCE = ROOT / "data" / "raw" / f"{COLLECTION}.csv"
OUTPUT = ROOT / "output" / COLLECTION
RESEARCH = ROOT / "research"
PRIVATE_SCRIPTS = ("measure", "report", "geodata", "boundaries", "surveys", "extras")
PRIVATE_DOCS = ("ASSESSMENT.md", "HANDOFF.md", "RESEARCH_BRIEF.md")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).splitlines()


def check_repository():
    require(Path(git("rev-parse", "--show-toplevel")[0]).resolve() == ROOT,
            "Run from the georeferencing repository.")
    for actual, expected in ((assess.F, SOURCE), (assess.RES, RESEARCH), (assess.OUT, OUTPUT)):
        require(actual.resolve() == expected, f"Unexpected workspace path for {expected.name}")

    private = [
        *PRIVATE_DOCS, *(f"scripts/{name}.py" for name in PRIVATE_SCRIPTS),
        SOURCE.relative_to(ROOT).as_posix(), "evidence/example.json",
        "research/locality_investigations/example.json", "output/example/report.md",
        "local/build/layout.json", ".env",
    ]
    ignored = set(git("check-ignore", "--no-index", "--", *private))
    missing = set(private) - ignored
    require(not missing, f"Missing Git exclusions for {sorted(missing)}")
    tracked = git("ls-files", "--cached", "--ignored", "--exclude-per-directory=.gitignore")
    require(not tracked, f"Private or ignored files in the Git index: {tracked}")
    print("Repository paths and Git exclusions passed.", flush=True)


def check_checkpoint():
    for name in [*PRIVATE_DOCS, *(f"scripts/{s}.py" for s in PRIVATE_SCRIPTS)]:
        require((ROOT / name).is_file(), f"Restore the private workspace first. Missing {name}")
    progress = json.loads((RESEARCH / "progress_manifest.json").read_bytes())
    require(progress["deliverables"] == OUTPUT.relative_to(ROOT).as_posix(),
            "Unexpected output folder in progress manifest.")
    batches = {p.stem for p in (RESEARCH / "locality_investigations").glob("*.json")}
    with (RESEARCH / "batch_register.csv").open(encoding="utf-8-sig", newline="") as handle:
        registered = [row["batch"] for row in csv.DictReader(handle)]
    require(batches == set(registered) and len(batches) == len(registered) == progress["batchFiles"],
            "Investigation files and batch register disagree.")
    print(f"Verified {len(batches)} investigation batch names.", flush=True)
    subprocess.run([sys.executable, "-B", "-X", "utf8", "scripts/check_delivery.py"],
                   cwd=ROOT, check=True)
    if "reconciliation" in progress or (RESEARCH / "atlas_exports/current.json").exists():
        subprocess.run([sys.executable, "-B", "-X", "utf8", "scripts/check_reconciliation.py"],
                       cwd=ROOT, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", action="store_true", help="Verify the private research files too")
    args = parser.parse_args()
    try:
        check_repository()
        if args.checkpoint:
            check_checkpoint()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Workspace check failed: {error}") from error
