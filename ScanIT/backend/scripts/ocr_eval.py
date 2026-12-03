"""Measure OCR quality on label photos and whether it changes the allergen result.

    python scripts/ocr_eval.py                      # all images in tests/fixtures/labels
    python scripts/ocr_eval.py path/to/photo.jpg    # one photo (prints OCR text + flags)

For each image with a matching <name>.txt ground truth it reports:
  word accuracy  — share of ground-truth words found in the OCR output
  allergens      — what ScanIT flags (all 9 allergens) from OCR text vs. from the true text
Misread words are printed: they are exactly what Label Error Memory is built to learn.
"""
from __future__ import annotations

import re
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.allergens.data import ALLERGENS  # noqa: E402
from app.services import matcher, ocr  # noqa: E402

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "labels"
WORD = re.compile(r"[a-z0-9]+")


def flags(text: str) -> dict[str, str]:
    return {r["key"]: r["level"] for r in matcher.analyze(text, list(ALLERGENS))["allergens"]}


def word_report(truth: str, got: str) -> tuple[float, list[tuple[str, str]]]:
    a, b = WORD.findall(truth.lower()), WORD.findall(got.lower())
    sm = SequenceMatcher(None, a, b, autojunk=False)
    hits = sum(bl.size for bl in sm.get_matching_blocks())
    misreads = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace":
            misreads.append((" ".join(a[i1:i2]), " ".join(b[j1:j2])))
    return hits / max(len(a), 1), misreads


def main(argv: list[str]) -> int:
    images = [Path(p) for p in argv] or sorted(FIXTURES.glob("*.jpg")) + sorted(FIXTURES.glob("real/*.jp*g"))
    if not images:
        print("No images found.")
        return 1
    worst_ok = True
    for img in images:
        t0 = time.time()
        got = ocr.read_label(img.read_bytes())
        secs = time.time() - t0
        truth_file = img.with_name(img.stem.rsplit("_", 1)[0] + ".txt")
        print(f"\n=== {img.name}  ({secs:.1f}s)")
        if not truth_file.exists():
            print(got)
            print("flags:", flags(got))
            continue
        truth = truth_file.read_text()
        acc, misreads = word_report(truth, got)
        f_truth, f_got = flags(truth), flags(got)
        missed = {k: v for k, v in f_truth.items() if k not in f_got}
        print(f"word accuracy: {acc:.0%}")
        if misreads:
            print("misreads:", "; ".join(f"{t!r}->{g!r}" for t, g in misreads[:12]))
        print("flags (truth):", f_truth)
        print("flags (OCR):  ", f_got)
        if missed:
            worst_ok = False
            print("!! MISSED ALLERGENS:", missed)
    return 0 if worst_ok else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
