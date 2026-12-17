# Ruko — Embeddathon 2026 Submission

## Title
**Ruko** (*Savdhaan rahiye, satark rahiye.*)

## One-line pitch
A multilingual scam checker, recovery guide, and scam radar for India, powered solely by BharatGen's Param 2 Embedding model.

## Description (~150 words)
Scam messages in India arrive in many languages and rarely use the same words twice. **Ruko** helps people pause before they pay, across a web app and a Telegram bot (`@ruko_scam_bot`), in English, Hindi, Tamil, and Hinglish.

1. **Ruko (Check):** Paste (with the Paste button) or forward a suspicious message. Param 2 embeds the text and compares it against known scam and normal examples. Ruko gives a clear verdict (with a read-aloud button), shows the checked message with the dangerous line highlighted in red, compares fake links against official domains, and offers **Copy complaint text**, **Warn my family** on WhatsApp, and **Warn others, anonymously**.
2. **Sambhalo (Steady):** If someone already paid or shared an OTP, they can describe what happened in their own words to get immediate recovery steps, **1930**, and **cybercrime.gov.in**.
3. **Batao (Tell):** Users can report scams anonymously. Similar reports in different languages are grouped into one campaign on the **scam radar**.

## How it uses Param 2 Embedding
**`param2-embedding` is the only AI model in Ruko.** No LLMs, other embedding models, or re-rankers are used; all user-facing text is pre-written.
- **Scam detection (`jaanch_engine.py`):** Embeds incoming messages and compares them by cosine similarity against precomputed scam and normal vectors. On a fresh 38-message test set, rules alone catch **0/16** scams, while rules + Param 2 catch **15/16** (94%) with 20/22 normal messages left without a warning.
- **Dangerous-line highlight (`jaanch_engine.py`):** For multi-sentence scams, embeds sentences in one batched call to highlight the most suspicious line.
- **Incident matching (`madad.py`):** Embeds a user's free-text description of what happened and matches it to precomputed incident types.
- **Cross-lingual radar (`nazar.py`):** Embeds redacted scam reports to group the same scam across languages into one campaign.

## Problem Statement Checklist

| Requirement | Status | Notes |
|---|---|---|
| Working product using **Param 2 Embedding** as the only AI model | Done | Verified in `embedding_client.py`; no LLM or re-ranker |
| Works in at least two languages | Done | English, Hindi, Tamil, and Hinglish |
| **The code** in one submission link | Done (local) | 54 offline unit tests pass (`unittest`) |
| **README** explaining the product & listing every model call | Done | `README.md` lists every runtime and offline call |
| **Short evaluation** of how well it works | Done | `EVALUATION.md` with metrics, failures, and limits |
| **Link to a live demo** (optional) | Not done | Not deployed yet (optional per rules) |
| **1-minute demo video** | Not done | Script ready in `VIDEO.md` (works offline with 5 chips) |
| **Public repo / accessible link without secrets** | **Action needed** | Repo is currently private; strip private endpoint URL from `API_DOCS.md` and git history before making public |
