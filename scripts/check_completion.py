"""Reconcile decisions against the earlier ledger. No network calls or other projects."""
import csv, gzip, hashlib, json
from collections import Counter
from assess import F, RES, HASH, OUT, dump

def sha(p):
    with p.open("rb") as h:
        return hashlib.file_digest(h, "sha256").hexdigest()

def read_rows(p):
    opener = gzip.open if p.suffix == ".gz" else open
    with opener(p, mode="rt", encoding="utf-8-sig", newline="") as h:
        yield from csv.DictReader(h, strict=True)

def compare(res=RES, out=OUT):
    prior = RES / "baseline_67533.csv.gz"
    with gzip.open(prior, "rb") as h:
        fingerprint = hashlib.file_digest(h, "sha256").hexdigest()
    assert fingerprint == "40c2bb68227bd3d6ca7c5d76016d2babd13163d6092bd004ec75db69b5f26925"
    assert sha(F) == HASH
    current = res / "specimen_review_ledger.csv"
    regpath = out / (F.stem + "_Locality_Registry.csv")
    registry = {r["Locality ID"]:r for r in read_rows(regpath)}
    m = json.loads((res / "progress_manifest.json").read_bytes())
    done, unresolved, open_ = "Reviewed and resolved", "Reviewed but unresolved", "Awaiting review"
    labels, proven = set(), set()
    counts, before, now, confidence, outcomes, previously_open = (Counter() for _ in range(6))
    research = {}
    for x in read_rows(res / "investigations.csv"):
        key = (x["registryID"], x["caseID"])
        assert key not in research
        research[key] = set(x["sourceIDs"].split(", "))
        assert "" not in research[key]
        if x["original"]:
            labels.add(x["original"])
    for old, row in zip(read_rows(prior), read_rows(current), strict=True):
        sid = row["gbifID"]
        assert sid not in proven
        proven.add(sid)
        assert all(old[k] == row[k] for k in ("sourceRow","gbifID","occurrenceID","catalogNumber","type","identityCheck"))
        was, new = old["stage"], row["stage"]
        before[was] += 1
        now[new] += 1
        if was == open_:
            previously_open[new] += 1
            outcomes[old["outcome"]] += 1
        else:
            assert all(old[k] == row[k] for k in ("outcome","stage","caseID","localityID"))
            if old["releaseReview"] != row["releaseReview"]:
                assert row["releaseReview"] == "Suppress map and spatial export"
                counts["priorMapHoldsAdded"] += 1
        if new == open_:
            continue
        site = registry[row["localityID"]]
        assert row["caseID"] and row["reviewDate"] and new in (done, unresolved)
        refs = research[row["localityID"], row["caseID"]]
        assert refs
        extra = bool(refs - {"S0"})
        counts["referencesBeyondInput"] += int(extra)
        if new == done:
            assert extra and site["Latitude"] and float(site["Radius (m)"]) > 0
            confidence[site["Confidence"]] += 1
            counts["above100km"] += int(float(site["Radius (m)"]) > 100000)
            counts["externalModerateOrHigher"] += int(site["Confidence"] in {"Moderate", "High", "Very high"})
            counts["blankOrUnknownProposals"] += int(site["Verbatim locality"] in ("","UNKNOWN"))
    changed = set()
    for c in read_rows(RES / 'previous_proposal_changes.csv'):
        site = registry[c['registryID']]
        assert c['registryID'] not in changed and site['Verbatim locality'] == c['originalLabel']
        changed.add(c['registryID'])
        assert c['records'] == site['Specimens']
        assert (float(c['priorLat']), float(c['priorLon']), int(c['priorRadius'])) == (42.44, -103.82, 30000)
        assert all(float(site[f]) == float(c[k]) for f,k in
                   [('Latitude','newLat'), ('Longitude','newLon'), ('Radius (m)','newRadius')])
        assert 'N117' in site['Source IDs']
        counts['previousProposalChanges'] += int(c['records'])
    assert len(changed) == 12 and counts['previousProposalChanges'] == 157
    assert before == {done:57922, unresolved:9611, open_:16776}
    assert len(proven) == m["total"] == 84309 and now[open_] == 0
    assert m["fullyReviewed"] == m["assessed"] == m["total"]
    assert len(labels) == m["investigatedLabels"] == 3455
    assert confidence == Counter(m["proposedConfidence"])
    assert sum(previously_open.values()) == 16776 and outcomes["Research in progress"] == 149
    assert all(now[k] == m["counts"][k] for k in (done, unresolved, open_))
    audit = dict(previousLedgerSHA256=fingerprint, currentLedgerSHA256=sha(current), snapshot=HASH,
                 previousStages=before, previousOpenOutcomes=outcomes, decisionsForPreviouslyOpen=previously_open,
                 currentStages=now, matchedIdentifiers=len(proven), completedNonblankLabels=len(labels),
                 unchangedEarlierOutcomeCategoriesAndIDs=67533, proposedConfidence=confidence, counts=counts)
    dump(res / "review_transition.json", audit)
    print("Verified transitions", previously_open, counts)
    return audit

if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without optimization to enable all checks.")
    compare()
