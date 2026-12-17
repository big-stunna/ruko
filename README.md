# Ruko

**Live demo: https://ruko-scam-check.onrender.com** (free hosting: the first visit after a quiet period can take up to a minute to load)

**Savdhaan rahiye, satark rahiye.** A scam checker for India, built on BharatGen's Param 2 Embedding model for Embeddathon 2026 (Problem Statement 1).

Three things, on a website and a Telegram bot:

- **Ruko** (wait): paste (with the Paste button) or forward a message that feels off. Ruko shows the verdict, displays the checked message with the **dangerous line highlighted in red**, reads the verdict aloud, and offers **Copy complaint text**, **Warn my family** on WhatsApp, and **Warn others, anonymously**.
- **Sambhalo** (steady): already paid or shared an OTP? Describe what happened and get the right steps, with 1930 and cybercrime.gov.in.
- **Batao** (tell): report a scam anonymously. The same scam in different languages is grouped into one campaign on the **scam radar**.

Interface in English, Hindi, Tamil and Hinglish, with a **Big text (`Aa`)** toggle for easier reading. Telegram: [@ruko_scam_bot](https://telegram.me/ruko_scam_bot)

## How it works

1. Param 2 turns the message into a vector.
2. We compare it, by cosine similarity, with precomputed vectors of known scam messages and ordinary messages (including ordinary ones that sound scary).
3. Deterministic rules check links against official domains and look for OTP/PIN requests, APK installs and similar.
4. The verdict and every sentence shown to the user are picked from pre-written text. **Nothing is generated.**

## Every call the product makes to a model

The only model is **`param2-embedding`**. No LLM, no other embedding model, no re-ranker. All product features go through one function, `Param2Client.embed()` in [`embedding_client.py`](embedding_client.py). The only other code that contacts the model is the admin's "Test key" check in [`admin.py`](admin.py), listed below.

### While the product is running

| When | Call site | What is sent | Used for |
|---|---|---|---|
| A message is checked (web or Telegram) | `jaanch_engine.py`, `JaanchEngine.check()` | The message text | Similarity to scam and normal examples |
| The message looks like a scam by meaning and has two or more sentences (second call of the same check) | `jaanch_engine.py`, `JaanchEngine.check()` | The message's sentences, in one batched request | Finding "the line to worry about" |
| An admin tests or replaces the API key at `/admin` (off unless `ADMIN_PASSWORD` is set) | `admin.py`, `_works()` | The fixed string `key check` | Confirming the new key works before saving it |
| Someone describes what happened in their own words | `madad.py`, `respond()` | The description | Matching it to a known incident type |
| Same, only if `data/incident_vectors.json` is missing | `madad.py`, `_load_incident_vectors()` | Our fixed incident descriptions | Rebuilding reference vectors. Does not happen with this repo as shipped |
| Someone taps "Warn others" / "Batao" | `nazar.py`, `add_report()` | The message, **after** phone numbers, codes and similar are redacted | Grouping it with similar reports |
| Seeding demo radar data (manual command) | `nazar.py`, `seed_demo_data()` | Fixed demo messages | Demo campaigns |

Identical texts are served from a local cache and not sent again. Tapping one of the incident buttons, opening the radar and changing language make **no** model call. In Telegram groups, a message is only sent if our local rules already found a red flag.

### Offline scripts (development only, never run by the app)

All use the same client and the same model.

| Script | Purpose |
|---|---|
| `precompute_corpus.py`, `build_patterns.py` | Embed the reference examples |
| `precompute_madad_vectors.py` | Embed the incident descriptions |
| `evaluate_jaanch.py`, `tune_jaanch.py` | Evaluation and threshold tuning |
| `phase1_audit.py` | One-time API check |

The only other network service is the Telegram Bot API (`telegram_bot.py`), used to receive and send chat messages. It is not a model.

## Evaluation

On a fresh set of 38 messages: **15 of 16 scams marked red**, 20 of 22 normal messages left without a warning. With the model switched off, our rules alone catch 0 of the 16. Details, failures and limits are in [EVALUATION.md](EVALUATION.md).

## Languages tested

English, Hindi, Tamil, Bengali, Marathi and Hinglish (Hindi in Latin script) appear in the evaluation sets. The interface is in English, Hindi, Tamil and Hinglish. We have not tested the other languages Param 2 supports.

## Run it

Python 3.10+. No packages to install.

Create `.env.local`:

```
PARAM_API_URL=<your Param 2 embeddings endpoint>
PARAM_API_KEY=<your key>
TELEGRAM_BOT_TOKEN=<optional, only for the bot>
```

```bash
python3 server.py         # website on http://localhost:8000 (and /admin if ADMIN_PASSWORD is set)
python3 telegram_bot.py   # Telegram bot (long polling)
python3 -m unittest tests_phase3 tests_phase4 tests_phase5 tests_phase6 tests_explain tests_location_admin
```

Behind a reverse proxy, set `TRUST_PROXY=1` so rate limiting sees the visitor's address.

### Without an API key

The five example messages on the check page work with no key and after the hackathon's API access ends: their Param 2 vectors are precomputed in `data/demo_vectors.json`. Skip `.env.local`, run `python3 server.py` and tap an example. Any other message needs a key.

## Privacy

- Checked messages are sent to Param 2 and their vectors are cached locally by the server. They are not published.
- Reports are redacted before they are stored, and a report's text is shown on the radar only after three reports of the same scam. Redaction is pattern-based and can miss things such as names.
- Ruko never opens links from a message.

## Data and credits

- Reference and test messages are **synthetic, written with AI assistance**. They are in [`data/`](data/).
- Official domains and helplines are from the respective organisations' websites; sources are listed in [`data/services.json`](data/services.json) and [`data/incidents.json`](data/incidents.json).
- Fonts: [Anek](https://github.com/EkType/Anek) by Ek Type, SIL Open Font License ([`web/fonts/LICENSE`](web/fonts/LICENSE)).
- Built with help from AI coding tools (Claude Code, Codex, Antigravity), as the rules allow. No AI other than Param 2 runs in the product.
