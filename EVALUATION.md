# Evaluation

Measured on 17 December 2026 with the code in this repository and the live `param2-embedding` model.

## Scam checker (Ruko)

A message gets one of three outcomes: **red** (don't reply), **be careful** (amber warning), or **no warning** ("we can't be sure", or a match with an official website).

### Fresh test set: `data/test2.jsonl` (38 messages)

Written after the reference examples, and not used to build them.

| | Red | Be careful | No warning |
|---|---:|---:|---:|
| Scams (16) | **15 (94%)** | 1 (6%) | 0 |
| Normal messages (22) | 1 (5%) | 1 (5%) | **20 (91%)** |

### Larger set: `data/final.jsonl` (120 messages)

We looked at results on this set while developing, so treat it as a regression set and not as a held-out score.

| | Red | Be careful | No warning |
|---|---:|---:|---:|
| Scams (78) | 73 (94%) | 5 (6%) | 0 |
| Normal messages (42) | 0 | 0 | 42 (100%) |

### What Param 2 adds

Same messages, with only our link, number and keyword rules and no model:

| Scams marked red | Rules only | Rules + Param 2 |
|---|---:|---:|
| Fresh set | 0 / 16 | **15 / 16** |
| Larger set | 2 / 78 | **73 / 78** |

Most scams do not contain a bad link or a fixed phrase. They have to be caught by meaning.

### Reproduce

```bash
python3 evaluate_jaanch.py data/test2.jsonl data/final.jsonl
```

## Where it fails

- **False alarm:** "The fan stopped working, can you ask the electrician to come?" was marked red. It sits close to electricity-cut scams.
- **Under-called:** "आपका 10 लाख का मुद्रा लोन मंज़ूर है, पैसे पाने के लिए 3200 भेजें" (advance-fee loan scam) got *be careful* when it should have been red.
- **Under-called:** several messages asking the reader to install an unofficial refund app or give screen control, in Tamil, Bengali and Hindi, got *be careful* and not red.
- **Sambhalo (help)** is deliberately strict about guessing what happened. A description like "someone called and I read them the code on my phone" was not matched confidently, so the user is shown options to tap.

## Other checks

- **Sambhalo:** "I shared my OTP" style descriptions were matched correctly in spot checks in English, Hindi, Tamil and Hinglish. This was not measured on a labelled set.
- **Batao (radar):** 9 of 9 hand-written reports were grouped into the right campaigns across languages. This is a small spot check.
- 46 automated tests cover the rules, API routes, bot and report redaction (they run offline).

## Limits of this evaluation

- All test messages are **synthetic**, written with AI assistance. No real victims' messages were used.
- The sets are **small**. One message in the fresh set moves a percentage by 5 to 6 points.
- Translations and non-English test messages were **not reviewed by native speakers**.
- A "no warning" result never means a message is safe, and the product says so.
