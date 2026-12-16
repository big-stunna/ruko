"""One-time script to precompute data/incident_vectors.json using Param2Client."""
from __future__ import annotations

import json
from pathlib import Path

from embedding_client import Param2Client
from madad import INCIDENT_PROMPTS, INCIDENTS, VECTORS_PATH


def main() -> None:
    client = Param2Client()
    ids = [row["id"] for row in INCIDENTS]
    prompts = [INCIDENT_PROMPTS[incident_id] for incident_id in ids]
    vectors = client.embed(prompts)
    payload = dict(zip(ids, vectors))
    Path(VECTORS_PATH).write_text(json.dumps(payload))
    print(f"Saved {len(payload)} incident vectors to {VECTORS_PATH} (api_calls={client.api_calls})")


if __name__ == "__main__":
    main()
