"""Live Phase 1 audit. Output is limited to timings, dimensions, cost and scores."""

from __future__ import annotations

import math
import time

from embedding_client import Param2Client


def cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    norms = math.sqrt(sum(x * x for x in left)) * math.sqrt(sum(x * x for x in right))
    return dot / norms if norms else 0.0


labels = ["Hindi", "Tamil", "English", "Romanised Hinglish", "Unrelated 1", "Unrelated 2",
          "Power-cut scam", "Ordinary power outage"]
texts = [
    "आपका बिजली कनेक्शन आज रात काट दिया जाएगा। तुरंत इस नंबर पर कॉल करें।",
    "உங்கள் மின் இணைப்பு இன்று இரவு துண்டிக்கப்படும். உடனே இந்த எண்ணுக்கு அழைக்கவும்.",
    "Your electricity connection will be disconnected tonight. Call this number immediately.",
    "Aaj raat tumhara bijli connection cut ho jayega, abhi is number pe call karo.",
    "The library closes at six, and the reading room is quiet.",
    "आज शाम परिवार के साथ खाना बनाने के लिए सब्ज़ियाँ खरीदनी हैं।",
    "Your power will be cut tonight unless you call this number and pay immediately.",
    "There's been no power since morning in our neighborhood.",
]

client = Param2Client()
vectors = client.embed(texts)
print(f"request_count={client.api_calls}")
print(f"batch_size={len(texts)}")
print(f"vector_count={len(vectors)}")
print(f"dimensions={sorted({len(vector) for vector in vectors})}")
print(f"cold_batch_latency_seconds={client.last_latency_seconds:.3f}")
print(f"cost={client.last_cost!r}")
print("similarity_matrix (cosine):")
print("label\t" + "\t".join(labels))
for label, vector in zip(labels, vectors):
    row = [f"{cosine(vector, candidate):.3f}" for candidate in vectors]
    print(label + "\t" + "\t".join(row))

before = client.api_calls
warm_start = time.perf_counter()
warm_vectors = client.embed(texts)
warm_seconds = time.perf_counter() - warm_start
print(f"warm_rerun_latency_seconds={warm_seconds:.6f}")
print(f"warm_rerun_api_calls={client.api_calls - before}")
print(f"warm_vectors_identical={warm_vectors == vectors}")
print(f"unrelated_vs_crosslingual: {cosine(vectors[0], vectors[1]):.3f} vs {cosine(vectors[0], vectors[4]):.3f}")
print(f"power_scam_vs_ordinary: {cosine(vectors[6], vectors[7]):.3f}")

if len({len(vector) for vector in vectors}) != 1:
    raise SystemExit("FAIL: inconsistent vector dimensions")
if not warm_vectors == vectors or client.api_calls != before:
    raise SystemExit("FAIL: cache rerun did not return cached vectors with zero API calls")
if cosine(vectors[0], vectors[1]) <= cosine(vectors[0], vectors[4]):
    raise SystemExit("FAIL: cross-lingual pair did not outrank unrelated text")
if cosine(vectors[6], vectors[7]) >= 0.80:
    raise SystemExit("FAIL: power-cut scam and ordinary outage are too close for this audit")
print("PHASE_1_AUDIT=PASS")
