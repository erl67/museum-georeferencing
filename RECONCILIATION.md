# Rebuilding the internal CM Vertebrate Paleontology reconciliation

Museum Georeferencing owns the geographic decisions, uncertainty calculations,
source records, exceptions and amendments. The original museum data and the two
transferred display editions retain their own identities. Keep all collection
material, controls, ledgers, returns, workbook files and reports in the restored
private checkout. A fresh code clone cannot reproduce an investigation.

## Find the authoritative checkpoint

Work in the local museum-georeferencing Git root. Begin with the project
instructions, current HANDOFF.md and the research documents. Run the checks
below in PowerShell. Stop on any error. The two last commands address an
existing successor. The original intake checker remains valid because the
independent baseline was preserved.

```powershell
git rev-parse --show-toplevel
python -B scripts/check_workspace.py --checkpoint
$intake = 'research/atlas_intake/CM_Vertebrate_Paleontology/2026-12-15'
python -B -X utf8 "$intake/check_intake.py"
python -B -X utf8 scripts/check_reconciliation.py --deep
Get-Content -LiteralPath research/atlas_exports/current.json
```

Use the explicit pointer and verify the manifest digest, scientific directory,
input hashes and return hash. A missing pointer, stale hash, invalid source
or missing file stops use. The original progress fields in
`research/progress_manifest.json` and unversioned scientific files describe
the independent study. The reconciliation member describes the current work.
The top-level investigation JSON files and dated intake are fixed dependencies.
Do not run the original in-place build commands over them.

Read the dated report first. Inspect the pair queue and the detailed priority
table. A pair can have some reviewed and some pending members. Use the example
gbifID in the priority table to find an actual outstanding row. Retain the
foregoing version until a successor has passed its checks. Keep the full
private backup with the previous handoff, source and software.

## Evidence and case membership

1. Read the five instructions in the dated intake. Query the immutable
   `reconciliation.sqlite` comparison and case_queue. Join decisions to the
   raw snapshot in source order. Check all identifiers, literal locality,
   formation, individual event, field number, preparation, provenance and
   conflicting flags. The `Change_Log` table includes both older and selected
   values, distances in metres, previous decision and row digest. Use the exact
   phase and card index to recover the earlier display notes and alternatives.
2. Investigate the underlying claims. Check actual maps, date, scale, datum and
   alternative sites. Distinguish a published station from a later
   interpretation, a source from its derivatives, and a collection site from
   the site of manufacture of a cast. Save new controls and the second reading
   under `evidence/reconciliation/`. Record inaccessible leads and explain the
   resulting limits. Keep source restrictions and historic map holds separate.
3. Add a dated JSON batch to `research/locality_investigations/reconciliation/`.
   Use `sources` keyed by stable ID and `rules` with a stable id, exact
   locality/investigation pairs and expected count. Each rule cites sources in
   that file. Include dates, title, access, rights, origin, locator, claim,
   HTTPS URL or null and explicit card eligibility. Keep unavailable, duplicate
   and private links out of the visible source list. Different readings of one
   publication do not provide independent locality control.
4. Use explicit lists of gbifID strings for `only` and `except`. Every
   occurrence belongs to at most one current rule. After a split, narrow the
   former membership explicitly and give amended results a later revision.
   To leave prior batches untouched, append a later-sorting replacement batch.
   Its `supersedesRules` maps each replaced rule ID to its original batch file
   SHA-256. Each new rule uses a fresh ID and one `replacesRule`. It inherits
   all original source IDs and may add sources declared in the new file.
   The loader checks the old file digest, strict revision increase, disjoint
   membership and exact coverage of each predecessor. Never edit a pinned file.
   A catalogue note is accepted only when it resolves to one member within the
   already verified set. Record the prior interpretation and reason for
   changing it. Keep old decisions and frozen inputs intact.
5. Record place, scope, parent and aliases as supported. Write the method,
   confidence, competing interpretations, second check, budget, next evidence
   and a short card note. Store a WGS 84 latitude, longitude and positive radius
   in metres for each accepted point. Preserve provisional points individually
   with an explicit reason for any unknown radius. A reviewed unresolved case
   has no selection. Unassigned occurrences stay pending.
6. Add the milestone's source-linked findings and remaining limitations in
   `research/reconciliation/<checkpoint>.md`. The builder inserts them into
   the report. Include affected groups from the dated amendments and any
   corrections to earlier readings.

## Stage, inspect and seal

Use the Python environment and bundled spreadsheet tools described in README.md
with requirements.txt. The staging interpreter must have the GIS dependencies.
The schema check can use a separate Python with geographiclib, fastjsonschema
and jsonschema. Use Python without optimization. Node must resolve the
Artifact Tool package from `local/build/reconcile/`. Supply a new chronological version
in YYYY-MM-DD-rNN format. The following commands are separate gates.

```powershell
$version = Read-Host 'New checkpoint'
python -B -X utf8 scripts/reconcile.py stage $version
python -B -X utf8 scripts/check_reconciliation.py --stage $version
python -B -X utf8 scripts/reconcile.py workbook $version --prepare
```

Stage replays the original 105 investigation files and all saved reconciliation
batches. It verifies exact original membership, disjoint selectors, source
order, raw fields and previous decisions. All comparison classes are retained.
The return is source-ordered UTF-8 JSON Lines in a gzip stream with mtime 0.
The scientific CSVs and two GeoJSON layers come from the same decisions.

The reconciliation workbook uses the project's own template checks and
print settings by default. The nine rendered sheets, formula caches, frozen
headers and font styles are checked before or during assembly. Environments
with the earlier spreadsheet utilities may still pass `--tools $sheetTools`
to use the legacy formatting step. Both paths require the final cell audit.

Inspect the staged scientific tables in `local/build/reconcile/<checkpoint>/`
and the rendered workbook previews in the parent scratch directory. Review
large and small changes, scope, dispute flags, source links, duplicate numbers,
type evidence, every spatial exception, extent, circle sizes and the blank
point cases. The workbook checks read the resulting worksheet XML back
against the actual CSV cells. `--prepare` refreshes the original worksheet
cache. That option can be omitted when the existing cache is verified against
this immutable raw snapshot. The cache is never a scientific input.

```powershell
python -B -X utf8 scripts/reconcile.py seal $version
python -B scripts/check_workspace.py --checkpoint
python -B -X utf8 scripts/check_reconciliation.py --deep
git diff --check
git status --short
```

Seal requires matching validation and workbook fingerprints. It refuses a
changed batch or changed evidence since staging. It snapshots the live rules,
controls, implementation and preceding handoff under the private export,
retains the previous pointer when present, verifies copies, then updates
the single current pointer atomically. The scientific files are in
`output/CM_Vertebrate_Paleontology/<checkpoint>/`. The return and manifest
are in `research/atlas_exports/<checkpoint>/`. Preserve every dated revision.
After an interrupted installation verify the actual hashes and reconcile
any unselected directories before proceeding. Never select a version by date
of modification or regenerate a missing scientific input from the web.

When pending reaches zero, the review queue continues to include conditional
positions, unresolved cases and other checks. The report and handoff list
priority follow-up from the reviewed records. A disposition at a regional
scale does not establish a collecting station. Keep the original independent
manifest counts separate from the reconciliation member.

## Future Atlas integration

Only after scientific adjudication, separate authorization and a tested
adapter, follow `ATLAS_WEB.md` and `atlas-return.schema.json` in the intake.
The current manifest explicitly blocks import. The Atlas has no direct
reader for this contract. The former preference rules cannot select the new
decisions. Do not send the research workspace to the website.

- Pin the pointer, manifest, return hash, review and batch hashes, raw bytes,
  dataset key, paired verbatim flags and base fingerprint. Stop for incomplete
  coverage, pending records, uncertain release authority or a disagreement.
- Load `CM_Vertebrate_Paleontology_Atlas_Return.jsonl.gz` in original order.
  Check all 84,309 identities, catalogue strings, labels and routes. Preserve
  the 25 collection-only rows outside the 84,284 individual entries. Do not
  update the scientific result inside the Atlas.
- `OPEN/` and method `Awaiting review` identify a pending record within the
  v1 unresolved status. `no_card` is an exclusion. `keep_base` retains the
  original. `use_selected` must match the chosen position and its origin.
  `unmapped` requires explicit suppression of every marker, direction and
  searchable coordinate. A null override in the old compiler would retain a
  base point. Block that conversion until the adapter supports actual removal.
- Respect real source restrictions, preserve catalogue values and validate
  the two coordinate orders. Atlas points are longitude then latitude.
  The signed search string is latitude then longitude. Keep citation order
  and numbering, deduplicate visible URLs, honor showOnCard and keep the
  supplied grid separate from papers supporting the locality identity.
- Test all routes, layers, marker and no-marker results, searches, both
  editions, type and duplicate cases, chunk hashes and rollback as specified
  in ATLAS_WEB.md. Any correction goes through a new research version here.
  Publication remains a separate decision.
