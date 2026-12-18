"""Measure how well the vision agent reads your photos.

1. Put photos in eval/photos/
2. In eval/expected.csv, list what is really in each one (separate items with ;)
3. Run:  .venv\\Scripts\\python evaluate.py
"""
import csv
import re
import sys
import time
from pathlib import Path

import agents

EVAL = Path(__file__).with_name("eval")


def same(a, b):
    """'eggs' matches 'egg', and 'milk' matches 'semi skimmed milk'."""
    def words(text):
        return {re.sub(r"(oes|s)$", lambda m: "o" if m[1] == "oes" else "", w)
                for w in re.findall(r"[a-z]+", text.lower())}
    x, y = words(a), words(b)
    return bool(x and y) and (x <= y or y <= x)


def score(expected, found):
    """Count matches, using each found item at most once."""
    left = list(found)
    hits = 0
    for item in sorted(expected, key=len, reverse=True):
        match = next((f for f in left if same(item, f)), None)
        if match is not None:
            left.remove(match)
            hits += 1
    return hits


def main():
    with open(EVAL / "expected.csv", newline="", encoding="utf-8-sig") as file:
        rows = [r for r in csv.DictReader(file) if (r.get("photo") or "").strip()]
    if not rows:
        sys.exit("eval/expected.csv has no photos listed yet.")

    lines = ["| Photo | Really there | Reported | Correct |", "|---|---|---|---|"]
    total_expected = total_found = total_hits = 0
    for row in rows:
        path = EVAL / "photos" / row["photo"].strip()
        if not path.exists():
            print(f"Skipping {path.name}: file not found")
            continue
        expected = [i.strip() for i in row["ingredients"].split(";") if i.strip()]
        new = not agents.CACHE.exists()
        before = len(list(agents.CACHE.glob("*.json"))) if not new else 0
        found = agents.find_ingredients(path.read_bytes())
        hits = score(expected, found)
        total_expected += len(expected)
        total_found += len(found)
        total_hits += hits
        lines.append(f"| {path.name} | {len(expected)} | {len(found)} | {hits} |")
        print(lines[-1])
        if len(list(agents.CACHE.glob("*.json"))) > before:
            time.sleep(6)  # stay under the free tier's per-minute limit

    if not total_expected or not total_found:
        sys.exit("Nothing to score.")
    summary = (f"\nIngredients found: {total_hits / total_expected:.0%} of what was there. "
               f"Correct: {total_hits / total_found:.0%} of what was reported.")
    (EVAL / "results.md").write_text("\n".join(lines) + "\n" + summary + "\n", encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
