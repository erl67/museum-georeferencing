# Working with the repository

## What belongs in Git

Use Git for reusable source code, environment requirements, methods and project
documentation. Before committing, review the file list and the contents of each
change in GitHub Desktop or with Git.

```powershell
git rev-parse --show-toplevel
git status --short --untracked-files=all
git diff --check
python -B scripts/check_workspace.py
```

The check compares the processing paths with the checkout, tests representative
[ignore rules](.gitignore) and flags ignored files already in the Git index.
Review new code and prose for embedded coordinates, locality clues, unpublished
interpretations and credentials. Use synthetic examples in public issues and
tests. Keep screenshots, workbook previews, GIS files and source extracts private.

## Restoring a local research workspace

Choose a local folder outside Google Drive. Restore the following material from
the **same approved checkpoint** at the indicated paths. A Git clone alone cannot
recover these files.

| Private material | Why it matters |
| --- | --- |
| `data/raw/CM_Vertebrate_Paleontology.csv` | Exact source bytes used for the occurrence joins |
| `research/` and `evidence/` | Hand-curated investigation batches, supporting sources, sidecars and audit records |
| `output/` | Verified deliverables for comparison with the next build |
| `RESEARCH_BRIEF.md`, `ASSESSMENT.md`, `HANDOFF.md` | Original mandate, snapshot description and current review queue |
| `scripts/measure.py` and `scripts/report.py` | Geometry controls and case narratives used in this collection's build |
| `scripts/boundaries.py`, `scripts/extras.py`, `scripts/geodata.py`, `scripts/surveys.py` | Collection-specific survey queries retained for provenance |

The original brief preserves the historical storage instructions. Use the local
paths in the [README](README.md) for all current work. Never substitute a fresh
download for the specified snapshot. The SHA-256 expected by
[`scripts/assess.py`](scripts/assess.py) is
`52be1e7e1165890e38e111f60f99b38293c3471049ba850cf1adefcf24f2da29`.

Run `python -B scripts/check_workspace.py --checkpoint` before resuming a
completed checkpoint. A failure can indicate a missing file, a mismatched
snapshot or an interrupted build. Check the reported file against the saved
manifest before regenerating anything. The delivery check compares saved
citations with the source register offline. It does not assess the scientific
claims behind them.

## Advancing the research

1. Read the [methodology](METHODOLOGY.md) and the local handoff. Preserve a
   private backup of the current checkpoint before a rebuild. Git cannot
   restore ignored files. Avoid cleanup commands that discard ignored content.
2. Add independent, documented decisions to `research/locality_investigations/`.
   Preserve raw labels and identifiers. Record conflicts and reasons for
   withholding an estimate. Keep working files inside `local/`.
3. Follow the [build sequence](README.md#reproducing-the-checkpoint). Compare
   the new ledger, map holds, workbook and output manifest with the previous
   checkpoint. Update the handoff and record any changed decisions.

Keep the original source citations, access limits and third-party rights with
the evidence. Publishing code or data, uploading research materials and changing
museum records each require separate authorization.
