"""Phase 2 data and sourcing audit. Prints the official channel registry for spot-checking."""
import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlparse

DATA = Path("data")
LANGS = {"en", "hi", "hinglish", "ta", "mr", "bn"}
LABELS = {"scam", "genuine", "benign"}
PHONE = re.compile(r"(?<!\d)(?:\+?91[ -]?)?[6-9]\d{9}(?!\d)")
EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)

def read_jsonl(name):
    rows = [json.loads(line) for line in (DATA / name).read_text().splitlines() if line.strip()]
    required = {"id", "text", "language", "label", "intent", "claimed_service", "synthetic"}
    for row in rows:
        assert required <= row.keys(), f"{name}: missing keys in {row.get('id')}"
        assert row["language"] in LANGS and row["label"] in LABELS, f"{name}: invalid enum {row['id']}"
        assert row["text"].strip() and row["synthetic"] is True, f"{name}: empty/non-synthetic {row['id']}"
        assert not PHONE.search(row["text"]) and not EMAIL.search(row["text"]), f"{name}: possible PII {row['id']}"
    assert len({r["id"] for r in rows}) == len(rows), f"{name}: duplicate IDs"
    assert len({r["text"].casefold().strip() for r in rows}) == len(rows), f"{name}: duplicate texts"
    return rows

corpus = read_jsonl("corpus.jsonl")
tuning = read_jsonl("tuning.jsonl")
final = read_jsonl("final.jsonl")
heldout = tuning + final
services = json.loads((DATA / "services.json").read_text())
incidents = json.loads((DATA / "incidents.json").read_text())
vectors = json.loads((DATA / "corpus_vectors.json").read_text())

assert len(services) >= 15 and len({s["id"] for s in services}) == len(services)
for service in services:
    assert service.get("official_domain") and service.get("source_url"), f"unsourced service: {service}"
    assert urlparse(service["source_url"]).scheme == "https", f"non-HTTPS source: {service['id']}"
    assert service["official_channel"] is None or service["official_channel"], f"bad channel: {service['id']}"
service_ids = {s["id"] for s in services}
assert set(vectors) == {r["id"] for r in corpus}, "corpus vector IDs do not match corpus examples"
assert all(len(vector) == 2048 for vector in vectors.values()), "expected 2048 dimensions for each corpus vector"
for row in corpus + heldout:
    assert row["claimed_service"] is None or row["claimed_service"] in service_ids, f"unknown service in {row['id']}"
assert len(incidents) >= 10 and len({i["id"] for i in incidents}) == len(incidents)
for incident in incidents:
    assert incident.get("steps") and incident.get("source_urls"), f"unsourced incident: {incident['id']}"
    assert all(urlparse(u).scheme == "https" for u in incident["source_urls"]), f"invalid source in {incident['id']}"

overlaps = []
for eval_row in heldout:
    best = max((SequenceMatcher(None, eval_row["text"].casefold(), train["text"].casefold()).ratio(), train["id"])
               for train in corpus)
    if best[0] >= 0.86:
        overlaps.append((eval_row["id"], best[1], round(best[0], 3)))

print(f"counts: corpus={len(corpus)} tuning={len(tuning)} final={len(final)} heldout={len(heldout)}")
print(f"language_counts: { {lang: sum(r['language']==lang for r in corpus) for lang in sorted(LANGS)} }")
print(f"incident_types={len(incidents)} services={len(services)}")
print(f"precomputed_vectors={len(vectors)} dimensions=2048")
print("official_channels_for_spot_check:")
for s in services:
    print(f"  {s['id']}: {s['official_domain']} | {s['official_channel'] or 'no number listed'} | {s['source_url']}")
print(f"corpus_test_near_duplicates (similarity >= 0.86): {len(overlaps)}")
for pair in overlaps[:20]:
    print(f"  {pair[0]} ~ {pair[1]} ({pair[2]})")
print(f"PII scan: passed for {len(corpus)+len(heldout)} synthetic messages (phone/email patterns)")
if len(corpus) < 300 or len(heldout) < 150 or len(tuning) == 0 or len(final) == 0:
    raise SystemExit("FAIL: dataset size/split requirement")
if overlaps:
    raise SystemExit("FAIL: near-duplicate text across corpus and held-out sets")
print("PHASE_2_AUDIT=PASS")
