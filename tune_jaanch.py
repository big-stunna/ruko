"""Pick the semantic thresholds on tuning + dev data only. The final and challenge sets are not read here."""
import json
from embedding_client import Param2Client
from jaanch_engine import JaanchEngine, red_flags
c = Param2Client(); e = JaanchEngine(c)
rows = [json.loads(l) for f in ("data/tuning.jsonl","data/dev.jsonl") for l in open(f)]
texts = [r["text"] for r in rows]
for i in range(0, len(texts), 16): c.embed(texts[i:i+16])
scored = []
for r, v in zip(rows, c.embed(texts)):
    scam, safe, _ = e.semantic(v)
    scored.append((r["label"] == "scam", bool(red_flags(r["text"])[0]), scam, safe))
S = sum(x[0] for x in scored); N = len(scored) - S
best = []
for t in [x/100 for x in range(58, 82, 2)]:
    for m in [x/100 for x in range(-4, 13, 1)]:
        caught = sum(1 for y, hard, a, b in scored if y and (hard or (a >= t and a-b >= m)))
        false = sum(1 for y, hard, a, b in scored if not y and (hard or (a >= t and a-b >= m)))
        best.append((false/N <= 0.06, caught, -false, m, t))
best.sort(reverse=True)
for ok, caught, f, m, t in best[:6]: print(f"threshold={t} margin={m}  caught {caught}/{S}  false {-f}/{N}")
