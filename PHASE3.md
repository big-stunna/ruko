# Phase 3: Jaanch

## Local run

1. Set `PARAM_API_URL` and `PARAM_API_KEY` in `.env.local`.
2. Run `python server.py`.
3. Open `http://localhost:8000`.

The browser calls only the same-origin `/api/check` route. That route uses `jaanch_engine.py`; every Param 2 request goes through `embedding_client.py`, with `User-Agent: param-client/1.0`. The API key stays on the server. Corpus vectors are loaded from `data/corpus_vectors.json`; no other model or inference service is used.

## Jaanch behavior

- Similarity retrieves the closest synthetic examples and claimed service.
- Deterministic checks flag unallowlisted and lookalike domains, punycode, shorteners, personal Indian mobile numbers, OTP/PIN requests, APK installation requests, and UPI transfer requests.
- Red flags take precedence over similarity. A message only receives `matches official channels` when it matches a genuine example and links to that service's allowlisted domain. Other inputs receive `can't verify`.
- User-supplied links are parsed as text and are never opened or fetched.
- Responses use prewritten text. Input is capped at 2,000 characters; the route has a 10-check-per-minute per-IP limit.

## Local audit results

`python3 -m unittest -v tests_phase3` passes 17 tests, covering URL normalization, all deterministic rules, negated warning copy, empty/long inputs, bill-message verdict separation, health/static routes, malformed JSON, request size, and rate limiting.

Live local HTTP smoke test:

```text
GET /health: 200 {"status": "ok"}
GET /: 200 Jaanch title: True
POST scam 200 verdict=red flags found red_flags=['domain_not_allowlisted', 'otp_or_pin_request'] similarity=0.8566 service=Kerala State Electricity Board
POST genuine 200 verdict=matches official channels red_flags=[] similarity=0.9 service=Kerala State Electricity Board
```

The page design detector returned `[]`. The four hook findings were fixed: removed the eyebrow, relaxed heading tracking, removed the thick side accent, and changed the cream background to cool blue-gray. The contrast follow-up was fixed by darkening muted text.

## Deployment preparation

`render.yaml` defines a Python web service, `/health` check, and private prompts for `PARAM_API_URL` and `PARAM_API_KEY`. Deployment and real-phone testing have not been performed; they require user approval and the team key entered privately in the hosting dashboard.
