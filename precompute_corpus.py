"""Precompute Param 2 vectors for the labelled corpus in safe batches of eight."""
import json
from pathlib import Path
from embedding_client import Param2Client

rows = [json.loads(line) for line in Path("data/corpus.jsonl").read_text().splitlines() if line]
client = Param2Client()
vectors = {}
batch_size = 8
for start in range(0, len(rows), batch_size):
    batch = rows[start:start + batch_size]
    embedded = client.embed([row["text"] for row in batch])
    vectors.update({row["id"]: vector for row, vector in zip(batch, embedded)})
    latency = client.last_latency_seconds or 0.0
    print(f"completed={len(vectors)}/{len(rows)} api_calls={client.api_calls} latest_latency_seconds={latency:.3f}", flush=True)

Path("data/corpus_vectors.json").write_text(json.dumps(vectors, separators=(",", ":")))
print(f"saved_vectors={len(vectors)} dimensions={sorted({len(v) for v in vectors.values()})} api_calls={client.api_calls}")
