# Museum Georeferencing

This project reconstructs historical collecting localities from museum records,
maps and published evidence. The first collection is Carnegie Museum of Natural
History Vertebrate Paleontology. Each proposal links the original occurrence to
a place interpretation, a geographic uncertainty radius and the evidence behind
the decision. Where the evidence falls short, the review records why the point
was withheld or what still needs investigation.

[Scientific method](METHODOLOGY.md) · [Repository and data handling](CONTRIBUTING.md) · [Working instructions](AGENTS.md)

## Start here

Work from a local checkout outside cloud-sync folders. The scripts resolve the
source and output paths from this repository. A fresh clone contains the shared
code and documentation. The source snapshot, evidence, case-specific scripts
and review products stay in a separate private workspace inside the checkout.

| Relative path | Contents |
| --- | --- |
| `data/raw/CM_Vertebrate_Paleontology.csv` | Immutable GBIF snapshot, 84,309 occurrences and 231 fields |
| `evidence/` | Maps, publications, geographic responses and their source notes |
| `research/locality_investigations/` | Curated decisions, sources and uncertainty budgets |
| `research/` | Review ledger, progress, manifests and verification results |
| `output/CM_Vertebrate_Paleontology/` | Workbook, scientific report, CSV tables and GIS layers |
| `local/build/` | Temporary workbook and rendering files |

Run the first command in any checkout. Run the second with a complete local
checkpoint to check the source, batches, evidence, deliverables and record counts.
Both commands are read-only and use Git and Python 3.11 or later.

```powershell
python -B scripts/check_workspace.py
python -B scripts/check_workspace.py --checkpoint
```

## Current internal research

Museum Georeferencing maintains the evidence and versioned geographic decisions.
The authorized Atlas comparison is limited to the transferred CM Vertebrate
Paleontology material. The 14 December independent study is the immutable baseline.
Use `HANDOFF.md` for current scope and the precise next work. Keep the complete
dataset, reports and GIS layers private. No external or institutional action is implied.

1. Start with `research/atlas_exports/current.json`. Verify the exact manifest hash
   and read the report and workbook under `output/CM_Vertebrate_Paleontology/<checkpoint>/`.
   Never choose a file by modification date. The current pointer identifies a
   research checkpoint. An incomplete checkpoint blocks import.
2. Join tables by Decision ID after checking the original row, gbifID,
   occurrenceID and literal catalogue string. Keep previous positions and budgets
   separate from current recommendations. The change log covers all occurrences.
   The pair queue and decision crosswalk account for splits and partial reviews.
3. Verify the intake with its own checker. For the richer check use
   `python -B -X utf8 scripts/check_reconciliation.py --deep` with the schema
   dependencies in the private workspace. Read [the rebuild guide](RECONCILIATION.md)
   before adding evidence or preparing another version.

## Using the independent baseline

Open `CM_Vertebrate_Paleontology_Research_Report.md` and
`CM_Vertebrate_Paleontology_Georeferencing_Review.xlsx` in the output folder.
The table below lists filenames after the common `CM_Vertebrate_Paleontology_`
prefix. The workbook can take time to open. Use a separate working copy for
sorting or annotations.

1. On Specimen Review, use Review Stage for the three-way count. Filter Review Outcome, Type Status and Release Review independently. Catalogue Number sorts plain integers numerically. Use the full value for a suffixed catalogue number such as 725 A. Find an exact record by gbifID or occurrenceID. Source Row is its original parsed record position including the header.
2. Read the uncertainty value in metres and the interpreted place together. A numbered quarry can retain a parent-area estimate. A blank latitude is intentional when unresolved. A blank map on a row with a proposed parent indicates a release hold. All estimates require review.
3. Use Locality Registry ID for the station interpretation. Pair it with Investigation ID to retrieve evidence and the uncertainty budget. Research Sources identifies the supporting passage, not just the publisher. Compare specific notes to Research Note and Source Identification. Always consult Original Data before revising a name, date or number.
4. Review the queue by priority within stage. It also contains resolved series with alternatives, sensitive contexts or type material. Many closures retain a next question. A record in the queue does not automatically count as unresolved.
5. Select a long cell and expand the formula bar to read its full text. Figures in Summary describe the saved checkpoint. Some totals and percentages are formulas, other counts are generated from the reconciled tables. Filters do not recalculate the overall research statistics. Excel link formulas display labels. Some preview applications do not activate them. Full URLs are in the CSV tables.

## File guide

| Asset | Use |
|---|---|
| Georeferencing_Review.xlsx | Nine-sheet review workbook with the original data, review ledger and supporting tables |
| Georeferencing_Review.csv | One review row per occurrence in source order, with URLs rather than display text |
| Darwin_Core_Recommendations.csv | Recommended terms and explicit original-value and project fields. Never import wholesale over source data |
| Locality_Registry.csv | One row per interpretation, with separate unresolved units and parent links |
| Research_Sources.csv | Source register, claims, locators, limitations, dates and rights information |
| Evidence_Associations.csv | Many-to-many case and source bridge |
| Uncertainty_Analysis.csv | Measured or inferred extents, rejected models and reasons for omissions |
| Unresolved_and_Priority_Review.csv | Next investigations, including checks on selected recommendations |
| Change_Log.csv | One dated comparison against the original per occurrence. Proposals only |
| Georeferences.geojson | Internal, unheld representative points with per-feature radius and count |
| Uncertainty_Circles.geojson | Geodesic display circles for internal map entries, with duplicate centre and radius combinations combined. See research/circle_index.csv |
| Research_Report.md | Metrics, interpretations, methods, source-linked examples and unresolved work |

The local `ASSESSMENT.md` records the source checksum, identifiers and original field inventory. Original Data preserves all 231 source fields. It stores plain catalogue integers as numbers and keeps the remaining fields as text. The review tabs also store complete Excel-compatible dates as dates. Catalogue suffixes, leading zeros, lists, and partial dates retain their original text. Import the CSVs explicitly as UTF-8 comma-separated text. Disable formula evaluation for imported source text because one preparation begins with a formula-like character.

## Audit trail

- [METHODOLOGY.md](METHODOLOGY.md) describes decisions, limitations, projections, status categories, release rules and evidence joins. [AGENTS.md](AGENTS.md) states working boundaries.
- `research/progress_manifest.json`, `research/verification.json`, batch_register.csv, checkpoints.csv, output_manifest.csv and evidence_inventory.csv record progress, file hashes and QA. Source claims, coordinates and assignments remain in `research/locality_investigations/` and the corresponding tables. The output registry, source, association, uncertainty and queue CSVs serve as canonical copies of those tables.
- specimen_review_ledger.csv has one row per record. investigations.csv, parent_localities.csv, locality_aliases.csv, candidate_locations.csv, priority_specimens.csv, source_register.csv and evidence_to_obtain.csv provide additional navigation. identifier_audit.csv, catalogue_collisions.csv and atlas_collection_fallback.csv identify crosswalk problems.
- jurisdiction_checks.csv records centre checks using modern boundaries. subdivision_checks.csv pairs the international and inferred centres with modern geographic units and notes discordant labels. geometry_checks.json records the independently calculated geometry subset. independent_section_checks.csv lists **nearby** controls within 0.025° for inspection. A nearby section may belong to a different investigation. Its box-corner distance is not a new minimum radius. Consult the actual documented survey extent.
- Only selected official maps, geographic responses and accessible publications are retained in evidence. Source sidecars give the request URL and file hash. The Soria control is a documented subset. Other support is preserved as links, findings and measured controls. No local access to museum accession books or confidential excavation files is assumed.
- `research/review_transition.json` compares the saved ledger with the preceding checkpoint in `research/baseline_67533.csv.gz`. The comparison checks all 84,309 identities and the fate of all 16,776 open records. The earlier 149 partial decisions are included in the latter figure. `research/previous_proposal_changes.csv` preserves the earlier and revised Running Water estimates for 157 records. `shared_centre_holds.csv` documents cases withheld from map products because another record uses the same held centre.
- `research/screening_sources.csv` indexes cached screening downloads, including the query and file hash. The companion table `screening_candidates.csv` contains identifiers of possible gazetteer and fossil index matches. Search hits may be unrelated. The case file records the interpretation. The screened data are unnecessary for reconstructing the output from the case files.
- `research/asia_map_controls.csv`, `research/map_controls.py` and `research/map_fit_checks.json` preserve repeatable graticule, similarity, scale-bar and cadastral checks. Keep these files internal with the evidence folder.

## Reproducing the original independent checkpoint in isolation

The scripts are configured for this one immutable file. They assert the snapshot hash, row count and relevant field names. Run from this directory. Output and research tables are regenerated, so preserve prior versions before advancing to a new checkpoint. Use a fresh scratch folder with several GB of free space. Original XML, intermediate workbooks, thumbnails and rendered map crops are temporary. No geographic network requests are needed to reproduce the assembly from the existing evidence.

Restore the [private workspace](CONTRIBUTING.md#restoring-a-local-research-workspace) first. The build used Python 3.12.14 with the versions in [requirements.txt](requirements.txt). In an isolated Python 3.12 environment, use `python -m pip install -r requirements.txt`. Workbook styling also requires Node.js, `@oai/artifact-tool` 2.8.134 and the bundled Spreadsheets `container_tools`. The Node package must resolve from `local/build/`. The optional public map inspection scripts use pypdfium2 and Pillow. Optional routing verification uses Playwright and headless Edge. Live lookups are not part of the rebuild.

In PowerShell, with an appropriate isolated Python and Node environment already active, set `$sheetTools` to the directory containing `set_default_font.py`, `check_style.py` and `check_formulas.py`. The commands below create the local scratch folder. Stop at the first failure. Run checks without optimized Python, since assertions are the validation gates.

```powershell
$scratch = Join-Path (Get-Location) 'local/build'
New-Item -ItemType Directory -Path $scratch -Force | Out-Null
python -X utf8 scripts/assess.py
python -X utf8 scripts/measure.py
python -X utf8 research/map_controls.py
python -X utf8 scripts/stream.py $scratch --original
python -X utf8 scripts/review.py
python -X utf8 scripts/admin.py
python -X utf8 research/subdivision_checks.py
python -X utf8 scripts/check_completion.py
python -X utf8 scripts/spatial_qa.py
python -X utf8 scripts/layout.py $scratch
Copy-Item -LiteralPath scripts/workbook.mjs -Destination $scratch
node (Join-Path $scratch 'workbook.mjs')
& ./scripts/format.ps1 -Scratch $scratch -Tools $sheetTools
python -X utf8 scripts/stream.py $scratch
python -X utf8 scripts/verify.py $scratch --install
python -X utf8 scripts/report.py
python -B scripts/check_workspace.py --checkpoint
```

The original workstation uses an isolated `local/gis/` directory for GIS packages and resolves the bundled Node dependencies from `local/build/`. The [delivery checker](scripts/check_delivery.py) runs as part of the checkpoint check and uses only standard Python.

The Windows formatter wrapper supplies a compatibility function for a POSIX-only file-mode operation. The formatting and formula checkers run on the rendered nine-sheet template. Large tables are inserted as streamed SpreadsheetML while retaining styles. The final audit parses the actual archive, verifies the populated values and blanks against every CSV row, checks link targets, summary caches, freezes, filters, alignments of identifiers, maps and source geometry, and then verifies the saved workbook checksum. Omit `--install` to test without copying the workbook. The install flag affects only this project folder. The final report adds validation and work-list metadata to the progress file. Re-run review.py and layout.py to start a new build cycle. Do not mix a template from one checkpoint with the tables from another.

To extend the evidence, inspect an existing JSON batch first. Assign stable source IDs, use exact labels from the inventory and document exclusions, citations, controls and the next research step. Confirm that the evidence still applies to every matched record and examine the unmatched rows. Curate the narrative in `scripts/report.py` and case notes when findings change. Update date handling before integrating a later session so source access dates remain historical. Keep all prior versions needed for comparison. External links and permissions can change.
