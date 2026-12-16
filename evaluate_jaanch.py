"""Score the Jaanch checker on a labelled set: python3 evaluate_jaanch.py data/challenge.jsonl [...]"""
import json, sys
from embedding_client import Param2Client
from jaanch_engine import JaanchEngine
client = Param2Client()
engine = JaanchEngine(client)
for path in sys.argv[1:]:
    rows = [json.loads(l) for l in open(path)]
    texts = [r["text"] for r in rows]
    for i in range(0, len(texts), 16): client.embed(texts[i:i+16])   # batch first; check() then hits the cache
    n = {True: {"red": 0, "careful": 0, "quiet": 0}, False: {"red": 0, "careful": 0, "quiet": 0}}
    for r in rows:
        out = engine.check(r["text"])
        tier = "red" if out["verdict"] == "red flags found" else "careful" if out["verdict"] == "can't verify" and out["red_flags"] else "quiet"
        n[r["label"] == "scam"][tier] += 1
    for is_scam, name in ((True, "scams"), (False, "normal")):
        c = n[is_scam]; total = sum(c.values())
        print(f"{path}  {name:6} (n={total}):  red {c['red']:2} ({c['red']/total:4.0%})   be careful {c['careful']:2} ({c['careful']/total:4.0%})   no warning {c['quiet']:2} ({c['quiet']/total:4.0%})")
