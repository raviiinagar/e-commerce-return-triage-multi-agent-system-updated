"""Delete only the eval-cache entries whose LLM calls fell back (rate-limited /
unavailable), so a subsequent `python -m eval.harness --sample 200` re-runs ONLY
those cases and keeps every case that already has a real LLM response.

Usage:
    python eval\\prune_failed_cache.py
    python -m eval.harness --sample 200      # re-runs only the deleted (failed) cases
"""

from __future__ import annotations

import json
from pathlib import Path

CACHE = Path(__file__).resolve().parent / "cache"


def _failed(path: Path) -> bool:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return True  # unreadable -> re-run it
    state = state.get("state", state)
    text = state.get("text_analysis") or {}
    policy = state.get("policy_assessment") or {}
    image = state.get("image_check") or {}
    if "unavailable; defaulted" in str(text.get("rationale", "")):
        return True
    if str(policy.get("status", "")) == "unavailable":
        return True
    if "analysis unavailable" in str(image.get("note", "")):
        return True
    return False


def main() -> None:
    if not CACHE.exists():
        print("No cache directory; nothing to prune.")
        return
    deleted = kept = 0
    for path in CACHE.rglob("*.json"):
        if _failed(path):
            path.unlink()
            deleted += 1
        else:
            kept += 1
    print(f"Pruned {deleted} failed/fallback cache files; kept {kept} good cases.")
    print("Now run:  python -m eval.harness --sample 200   (re-runs only the deleted cases)")


if __name__ == "__main__":
    main()
