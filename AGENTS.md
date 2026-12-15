# Operating rules

## Workspace

Use the local museum-georeferencing checkout as the project root. Confirm it with
`git rev-parse --show-toplevel` before doing any work. Run commands from that
checkout and resolve paths against it. Never use Google Drive or a parent folder
as a working directory, input fallback, scratch location or output destination.
The location and Git instructions in the archived `RESEARCH_BRIEF.md` have been
superseded. Its scientific and access requirements still apply.

- Read `README.md`, `CONTRIBUTING.md` and `METHODOLOGY.md`. For research, also read
  the local `RESEARCH_BRIEF.md`, `HANDOFF.md`, `ASSESSMENT.md` and `research/progress_manifest.json`.
  If the private workspace is missing, stop before rebuilding or substituting any data.
- Preserve `data/raw/CM_Vertebrate_Paleontology.csv` exactly. Keep evidence in `evidence/`,
  decisions in `research/`, scratch files in `local/build/` and deliverables in
  `output/CM_Vertebrate_Paleontology/`. Run `python -B scripts/check_workspace.py --checkpoint`
  on a completed checkpoint before resuming.
- Use the existing Git repository. Keep private materials out of version control.
  Leave changes unstaged for GitHub Desktop review unless instructed otherwise. No commits, pushes,
  publication, external uploads or changes to other repositories, sites or databases
  without explicit authorization.

## Scientific review

For the authorized CM Vertebrate Paleontology reconciliation use the transferred Atlas
research, supplied point, estimates and references as candidate evidence. Keep the intake
immutable and verify its checks before resuming. Count shared evidence once. This project
owns the resulting research decisions. Prior project release holds are historical context
for internal analysis. Respect actual source restrictions and deliberate generalization.
Other Atlas use remains routing only. No searches for unrelated earlier investigations or
unpublished coordinates. Keep this project internal.

Check the private current pointer and the reconciliation section in HANDOFF before
building. Keep the original independent checkpoint intact. New batches belong under
research/locality_investigations/reconciliation and outputs under a new dated revision.
Read the five instructions in the dated atlas_intake folder. A schema-valid return can
still be incomplete. Do not import, publish or change museum data.

Verify the snapshot SHA-256 before processing. Maintain a one-to-one review ledger in input order with gbifID, occurrenceID and source record index. Catalogue strings are not keys. Preserve raw values including typos and every blank. No speculative taxonomic corrections. Keep internal decisions separate from institutional verification. Record exceptions and contradictions.

Research place identities independently. Evaluate dates, people, field numbers, acquisition, historical geography, glacial and stratigraphic context as applicable. A shared name, taxon or event is a lead. Preserve separate sites, historical aliases and parent relationships. Use geographic, archival and scientific sources suitable to each claim. Examine the actual figure when relying on it. Track derivative sources, inaccessible leads, licensing, dates, maps and rejected candidates. Do not infer precision from decimal digits.

Only WGS 84 modern positions with defensible spatial support. Use GBIF point-radius guidance, explicit budgets and positive radii, or give reasons for a blank. Do not call a region a quarry fix. Quarantine sensitive cases and review exceptional groups, types and contradictions independently. Never map a withheld position. No curator endorsements. Keep unresolved separate from pending.

Save new evidence as new, non-overlapping rules with stable source IDs in research/locality_investigations. Rebuild from all saved batches. Update the manifest and HANDOFF after a milestone, preserving prior findings and recording any correction. Compare outputs against the source, inspect joins and review map extents before reporting progress. No unreviewed group inherits an estimate by default.
