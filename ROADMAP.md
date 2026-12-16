# Build roadmap: cybersecurity suite on Param 2 Embedding

You are building this project from scratch. This file is the full brief. The official problem statement is the PDF in this folder; if this file and the PDF disagree, the PDF wins.

**How to work:** do the phases in order. Every phase ends with an **Audit**. Run it for real, show the output, fix failures, and only then start the next phase. Never report something as working if you did not run it. Commit locally after each passed audit. Do not push or deploy without the user's approval. If something needs the user (keys, accounts, a decision), ask.

---

## 0. Context

### The hackathon
- BharatGen Embeddathon 2026, Problem Statement 1. Team of 1-2.
- Build window: **16 Dec 18:00 to 17 Dec 18:00 IST**. API access ends at 18:00 on the 17th.
- **Target: submitted by 15:00 IST on 17 Dec.**
- Deliverables, in one link: code, README listing **every call the product makes to a model**, a short evaluation. Live demo link is optional (we want one).
- Judged on: usefulness, how well it serves India, works end to end, quality of results, clarity of explanation.

### Hard rules (breaking these can disqualify the team)
1. **Param 2 Embedding is the only AI model in the running product.** No LLMs, other embedding models, re-rankers, translation APIs, OCR, speech-to-text (including the Web Speech API and Telegram transcription), or ML language detection.
2. Check dependencies for bundled models.
3. The product generates no text. Every user-facing sentence is pre-written or a fixed template.
4. The API key is team-only: server-side only, never in git, the client bundle, logs or screenshots.
5. Public datasets and open-source libraries are credited. Synthetic data is labelled as synthetic. AI assistance in writing data or code is disclosed in the README.

### The product
**"Check it before. Get help after. Warn everyone else."** Working name TBD ("Kavach" is taken by other projects).

One engine, three features, two front ends (website + Telegram bot):

| Feature | User input | Output | Param 2 used for |
|---|---|---|---|
| **Jaanch** (check) | A suspicious SMS/WhatsApp/email | Who it claims to be, red flags, fake link/number next to the official one, official channel | Semantic search |
| **Madad** (help) | "maine OTP de diya" or button taps | Incident type, ordered steps for the next 10 minutes, what the scammer may try next | Classification |
| **Nazar** (watch) | Anonymised reports | Same scam in different languages grouped into campaigns; what is spiking | Clustering |

### Product safety rules
- **Embeddings alone cannot tell real from fake** (a real bill reminder and a fake one mean the same thing). Embeddings identify the claimed sender and intent. Deterministic code decides red flags: domain not on the official allowlist, lookalike domain, personal mobile number, asks for OTP/PIN, asks to install an APK, asks for a UPI transfer, shortened link.
- Verdicts are exactly three: `matches official channels`, `red flags found`, `can't verify`. **Never say "safe".** A valid domain does not cancel other red flags.
- Low similarity means "not recognised". Close top-2 scores in Madad mean: ask a pre-written follow-up question, don't guess.
- "What may happen next" is worded as a possibility. Nazar says "likely linked".
- Never open or fetch links from user messages.
- Every official domain, helpline and instruction comes from an official source, with the source URL stored beside it. **Do not write them from memory.**

### Suggested stack
Next.js (App Router, TypeScript), server routes for the API, Tailwind, grammY for Telegram (webhook), Vercel for hosting. Corpus vectors precomputed and loaded in memory, cosine similarity in code. A small hosted store only if needed for Nazar reports and subscriptions.

### Env (`.env.local`, provided by the user)
```
PARAM_API_KEY=
PARAM_API_URL=
TELEGRAM_BOT_TOKEN=
TELEGRAM_WEBHOOK_SECRET=
```
The exact API format is in the organisers' email. Ask the user for the docs or sample code; do not guess it.

---

## Phase 1: API smoke test (30 min)
- [ ] `git init`, `.gitignore` containing `.env*` **before the first commit**
- [ ] Call Param 2 once. Record dimension, max input length, batch size, rate limit, latency, any query/document prefix it expects
- [ ] One client module for all embedding calls: timeout, retry with backoff, cache by text hash, call counter

**Audit**
- [ ] Same scam sentence in Hindi, Tamil, English and romanised Hinglish: print the similarity matrix
- [ ] Unrelated sentences score clearly lower
- [ ] A scam "power will be cut, call this number" vs. an ordinary "there's been no power since morning": note how far apart they are
- [ ] Cached rerun makes 0 API calls
- [ ] **Stop and tell the user if cross-lingual similarity is poor.** It changes the plan

## Phase 2: Data (1.5 h)
- [ ] 15 impersonated services (electricity, income tax, Aadhaar, PAN, e-challan, FASTag, PM-Kisan, India Post, major banks, telecom, etc.) with official domains/helplines + source URLs
- [ ] 300-600 example messages across scam intents, **plus genuine messages and harmless chat as negatives**, in English, Hindi, Hinglish, Tamil, Marathi, Bengali
- [ ] 10-15 incident types for Madad (OTP shared, money sent, APK installed, SIM swap, account takeover, sextortion, etc.) with sourced steps
- [ ] 150+ held-out test cases written separately, split into a tuning set and a final test set
- [ ] Precompute and save corpus vectors

**Audit**
- [ ] Schema validation passes for every file
- [ ] No exact or near-duplicate text between corpus and test sets
- [ ] Every official domain/number has a source URL; show the list to the user for a spot check
- [ ] No real person's data anywhere

## Phase 3: Engine + Jaanch, deployed (2 h)
- [ ] `check(text)`: embed, top-k match, extract URLs/numbers/UPI IDs with code, run rules, return structured verdict
- [ ] Website: one text box, verdict card with proof, clickable example messages
- [ ] Response strings pre-written per language
- [ ] Input length cap and basic rate limiting
- [ ] Deploy (after user approval)

**Audit**
- [ ] Unit tests for URL parsing and every rule, including `sbi.co.in.evil.com`, punycode, uppercase, Devanagari digits, shorteners
- [ ] Fake and genuine version of the same bill message get different verdicts
- [ ] "Good morning" and empty input do not get flagged
- [ ] Works on the live URL on a real phone
- [ ] grep the client bundle and git history for the API key: no hits

## Phase 4: Madad (2 h)
- [ ] Free text + quick buttons -> incident type -> checklist, 1930 and cybercrime.gov.in where applicable
- [ ] Pre-written follow-up question when the top two types are close
- [ ] One tap from a red Jaanch verdict into Madad
- [ ] "Warn my family" share link with a pre-written message

**Audit**
- [ ] Run all Madad test cases, print the confusion matrix
- [ ] "No network since morning" does **not** get a confident SIM-swap verdict
- [ ] Every incident type renders in every supported language, no missing strings
- [ ] Phase 3 tests still pass

## Phase 5: Telegram bot (1.5 h)
- [ ] Forward a message -> Jaanch reply with inline buttons
- [ ] `/start`, `/help` (Madad buttons), "where do I do X" official-site lookup
- [ ] Group guard: in groups, reply only when confidence is high **and** a hard red flag is present
- [ ] Webhook verifies Telegram's secret token header
- [ ] Same engine as the website, no duplicated logic

**Audit**
- [ ] User tests on a real phone: DM, forwarded message, every button, a group
- [ ] 20 harmless group messages: 0 bot replies
- [ ] Request without the secret header is rejected
- [ ] Stickers, photos, voice notes, very long messages: polite text reply or silence, no crash, no model call
- [ ] A duplicate webhook delivery does not produce a duplicate reply

## Phase 6: Nazar + alerts (2.5 h) (first to cut if behind)
- [ ] Strip phone numbers, names, account numbers, UPI IDs, emails **before** storing a report
- [ ] Online clustering: join the nearest campaign above a threshold, else start a new one
- [ ] Dashboard: campaigns, count, languages, trend, example messages; seeded data labelled "demo data"
- [ ] `/trending`, `/subscribe`, `/unsubscribe` on the bot
- [ ] Alerts send only for a reviewed campaign, so one user cannot broadcast to everyone

**Audit**
- [ ] The same scam in 4 languages lands in one campaign; a different scam does not
- [ ] Inspect stored rows: no personal data
- [ ] Spamming the same report does not inflate the count or trigger an alert
- [ ] A new report appears on the dashboard live
- [ ] Phase 3-5 tests still pass

## Phase 7: Evaluation (1.5 h)
- [ ] Tune thresholds on the tuning set only, then run the final test set once
- [ ] Report per language: Jaanch intent recall@1 and @3, Madad accuracy, false-positive rate on genuine messages, Nazar cluster purity, median latency
- [ ] Same test set against a plain keyword baseline
- [ ] One command reproduces it; write `EVALUATION.md`

**Audit**
- [ ] Every number in the write-up matches script output
- [ ] Sample sizes stated, synthetic data stated
- [ ] List 5 real failure cases honestly

## Phase 8: Polish + demo safety (1.5 h)
- [ ] Mobile-first UI; loading, error and empty states; accessible text size and contrast
- [ ] **API access dies at 18:00 on the 17th and judging may happen later.** Precompute results for all demo examples so they work without the API, and show a clear message for new input if the API is down. (The user is asking the organisers whether access continues.)
- [ ] Record a 1-minute video of the live website and bot **before 18:00**

**Audit**
- [ ] With the API key removed, the site loads and every demo example still works
- [ ] Full story end to end: scam received -> Jaanch red -> "I gave an OTP" -> Madad steps -> campaign visible in Nazar
- [ ] Someone who has never seen it completes a check without help

## Phase 9: README + submit (1.5 h)
- [ ] README: problem, demo link, bot link, video, screenshots, architecture diagram, setup steps
- [ ] **Model calls section**: every code path that calls Param 2, when, and with what. State that nothing else calls a model; Telegram is transport only
- [ ] Evaluation summary, limitations, credits, data sources, AI-assistance disclosure
- [ ] One link for submission

**Audit (disqualification check)**
- [ ] grep code and dependencies for any other model, AI SDK or inference endpoint
- [ ] Compare the README's model-call list with every call site in the code: exact match
- [ ] Secret scan of the working tree and full git history
- [ ] Fresh clone + README instructions = running app
- [ ] Open the submission link logged out, in a private window
- [ ] Ask the user for approval, then the team leader submits once

---

## Schedule (IST)

| By | Milestone |
|---|---|
| 16 Dec 22:00 | Phases 1-2 |
| 17 Dec 00:00 | Phase 3, live |
| 17 Dec 02:00 | Phase 4. Sleep |
| 17 Dec 08:30 | Phase 5 (start 07:00) |
| 17 Dec 11:00 | Phase 6 |
| 17 Dec 12:30 | Phase 7 |
| 17 Dec 13:45 | Phase 8, including video |
| **17 Dec 15:00** | **Phase 9, submitted** |
| 15:00-18:00 | Buffer only |

## If behind, cut in this order
1. Group guard
2. Alerts and `/subscribe`
3. Nazar dashboard (keep clustering as a simple list, or drop Nazar)
4. Languages (keep at least English, Hindi, Tamil)
5. Telegram bot entirely

**Never cut:** Jaanch working live, the evaluation, the model-call list, the video, the disqualification audit.

## Only the user can do these
- [ ] Put the API details in `.env.local`
- [ ] Create the bot in @BotFather and add the token
- [ ] Ask in the Techfest Doubt section: "Our product calls Param 2 Embedding at runtime. API access ends at 6 pm on 17 Dec. Will it remain available while judges evaluate live demos? If not, how should we make sure the product works for them?"
- [ ] Get the full scoring criteria from the briefing, if available
- [ ] Approve deploys and do the final submission
