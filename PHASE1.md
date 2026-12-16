# Phase 1: Param 2 API smoke test

## API client

All Param 2 requests go through `embedding_client.py`. It sends the organiser-required `User-Agent: param-client/1.0`, uses a 45-second timeout, retries transient failures with exponential backoff, caches vectors by SHA-256 of the exact input, and counts actual API requests. The API key is read from `.env.local` and is never logged.

## Observed API facts

| Field | Observation |
|---|---|
| Vector dimension | 2048 (confirmed by live batch and user report) |
| Batch behavior | 8 inputs accepted in one request; maximum batch size not established |
| Cold latency | 3.401 s for the 8-input audit batch; user previously measured 13 s for their first call |
| Warm cached rerun | 0.000069 s; 0 API calls |
| Cost | `None` from the response's top-level `cost` field |
| Maximum input length | Not specified by available API docs; not probed |
| Rate limit | Not specified by available API docs; not probed |
| Prefix requirement | No prefix used; cross-language audit passed with raw text |

## Live audit output

Run with `python3 phase1_audit.py`. Successful audit output (cosine similarity):

```text
request_count=1
batch_size=8
vector_count=8
dimensions=[2048]
cold_batch_latency_seconds=3.401
cost=None
similarity_matrix (cosine):
label\tHindi\tTamil\tEnglish\tRomanised Hinglish\tUnrelated 1\tUnrelated 2\tPower-cut scam\tOrdinary power outage
Hindi\t1.000\t0.973\t0.975\t0.943\t0.504\t0.536\t0.925\t0.684
Tamil\t0.973\t1.000\t0.949\t0.936\t0.495\t0.548\t0.900\t0.652
English\t0.975\t0.949\t1.000\t0.918\t0.504\t0.515\t0.924\t0.684
Romanised Hinglish\t0.943\t0.936\t0.918\t1.000\t0.505\t0.529\t0.849\t0.647
Unrelated 1\t0.504\t0.495\t0.504\t0.505\t1.000\t0.470\t0.487\t0.524
Unrelated 2\t0.536\t0.548\t0.515\t0.529\t0.470\t1.000\t0.518\t0.552
Power-cut scam\t0.925\t0.900\t0.924\t0.849\t0.487\t0.518\t1.000\t0.694
Ordinary power outage\t0.684\t0.652\t0.684\t0.647\t0.524\t0.552\t0.694\t1.000
warm_rerun_latency_seconds=0.000069
warm_rerun_api_calls=0
warm_vectors_identical=True
unrelated_vs_crosslingual: 0.973 vs 0.504
power_scam_vs_ordinary: 0.694
PHASE_1_AUDIT=PASS
```

The 403 was Cloudflare error 1010 caused by Python's default User-Agent, not by the API key. The explicit header fixed it.
