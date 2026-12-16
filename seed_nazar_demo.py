"""One-time explicit demo-data seeder; requires the configured Param 2 client."""
from __future__ import annotations

import json

from nazar import seed_demo_data


if __name__ == "__main__":
    print(json.dumps(seed_demo_data(), ensure_ascii=False, indent=2))
