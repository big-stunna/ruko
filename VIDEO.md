# Ruko — 60-Second Demo Video Script

Works **100% offline / without an API key** using the 5 built-in example chips (`data/demo_vectors.json`).
Start the server first: `python3 server.py` and open `http://localhost:8000` in your browser.

---

| Time | Action (what to click / show) | What to say |
|---|---|---|
| **0:00 – 0:07** | Show the Ruko home screen. Click **Aa** (Big text) on and off, or show the language selector (**English / हिन्दी / தமிழ் / Hinglish**). | "This is **Ruko** — a scam checker for India built on BharatGen's Param 2 Embedding model, with no LLM inside. It works in English, Hindi, Tamil, and Hinglish, with a Big Text mode for elders." |
| **0:07 – 0:18** | Click the chip **`Power cut threat, Hindi`**. Scroll slowly through the result: point to the **red verdict**, **The line to worry about** highlight, **This looks like a known scam**, and the **official domain comparison**. | "Let's check a Hindi electricity-cut scam. Ruko flags it red, highlights the exact line to worry about, matches it to a known scam by meaning, and compares the fake link against the official electricity board." |
| **0:18 – 0:25** | Point to **Call 1930** and **Copy complaint text**, then open **More options** to show **Warn my family**. | "If you already paid or shared an OTP, you can tap **Call 1930**, copy a ready-made complaint, or warn your family." |
| **0:25 – 0:34** | Scroll down to the examples and click **`Fake police call, English`** (*"This is CBI. You are under digital arrest..."*). | "Here's a digital arrest scam with no bad link at all. Rules alone miss this, but Param 2 catches it by meaning." |
| **0:34 – 0:42** | Scroll down to the examples and click **`Bill receipt, English`** (`kseb.in`). Then click **`Normal chat, Hinglish`**. | "An official KSEB receipt is recognised as an official channel, and normal Hinglish chat gets no warning." |
| **0:42 – 0:52** | Open **Batao** (scam radar) and toggle the **Your state** dropdown. Briefly open **Sambhalo** (help). | "On **Batao**, anonymous reports in different languages are grouped into one campaign, filterable by state. **Sambhalo** gives step-by-step recovery help." |
| **0:52 – 0:60** | Scroll back to the hero showing the **`@ruko_scam_bot`** Telegram button. | "Ruko is also live on Telegram at `@ruko_scam_bot` — helping people pause before they pay." |
