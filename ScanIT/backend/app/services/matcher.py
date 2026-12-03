"""Database-backed, conservative allergen candidate matching for a classroom demo.

The user's full 1,567-row reference table is searchable. Specific groups are
selectable in profiles; broad/ambiguous groups are retained but NOT treated as
validated allergy categories. Results are never a food-safety clearance.
"""
from __future__ import annotations
from collections import defaultdict
from difflib import SequenceMatcher
import re
from sqlalchemy import text as sqltext
from app.db import engine
from app.allergens.data import (
    ALLERGENS, SOURCE_DEPENDENT_KEYS, category_label, group_to_keys,
)

DISCLAIMER = (
    "Classroom prototype only. OCR and unverified ingredient mappings can miss allergens "
    "or raise false alarms. No match does not mean safe. Always check the original "
    "package label and relevant allergen statements."
)

# Compound names with words such as 'butter', 'cream', or 'milk' that do NOT
# imply dairy. Match whole phrases so actual milk ingredients still trigger.
NON_DAIRY = re.compile(
    r"(?i)\b(?:cocoa|cacao|shea|coconut|sunflower(?:\s+seed)?|peanut|almond|cashew|"
    r"apple|pumpkin(?:\s+seed)?|sesame|hazelnut)\s+butter\b|"
    r"\b(?:rice|oat|coconut|soy|almond|cashew|pea|hemp|flax|macadamia)\s+milk\b|"
    r"\b(?:coconut|oat|almond|cashew|soy|pea)\s+cream\b|"
    r"\bcream\s+of\s+tartar\b|\bbutter\s+(?:beans|lettuce)\b|\bmilk\s+thistle\b"
)

MARKER = re.compile(
    r"(?i)\b(made\s+in\s*a\s+facility\s+that\s+also\s+processes|"
    r"processed\s+in\s+a\s+facility|made\s+on\s+shared\s+equipment|"
    r"may\s+(?:also\s+)?contain(?:s)?(?:\s+traces?\s+of)?|"
    r"contains?\s*:|ingredients?\s*:|free\s+from\s*:?)"
)


def _section_at(label: str, position: int) -> str:
    section = "ingredients"
    for match in MARKER.finditer(label):
        if match.start() > position:
            break
        marker = match.group().casefold()
        if marker.startswith(("may ", "made ", "processed ")):
            section = "may_contain"
        elif marker.startswith("free"):
            section = "free"
        elif marker.startswith("contain"):
            section = "contains"
        else:
            section = "ingredients"
    return section


def _nondairy(label: str, start: int, end: int, key: str, alias: str) -> bool:
    if key != "milk" or alias.casefold() not in {"milk", "butter", "cream"}:
        return False
    return any(m.start() <= start and end <= m.end() for m in NON_DAIRY.finditer(label))


def _term_pattern(term: str):
    chunks = [re.escape(x) for x in re.split(r"[\s\-]+", term.strip()) if x]
    return re.compile(r"(?<!\w)" + r"[\s\-]+".join(chunks) + r"(?!\w)", re.I)


def _reference_terms() -> dict[str, dict[str, dict]]:
    """Load all specific mapped aliases from the active SQLite reference table.

    A missing reference table is a configuration error, NOT a silent fallback.
    This is important: a demo must not claim to be using the expanded DB when
    the process accidentally opened an empty SQLite file in another folder.
    """
    terms = defaultdict(dict)
    with engine.connect() as conn:
        rows = conn.execute(sqltext(
            "SELECT ingredient_alias, allergen_group, matching_type, review_status "
            "FROM allergen_reference"
        )).all()
    for alias, group, matching_type, review_status in rows:
        if not alias or not group or len(alias.strip()) < 3:
            continue
        for key in group_to_keys(group):
            normalized = alias.strip().casefold()
            entry = terms[key].setdefault(normalized, {
                "uncertain": False, "source_groups": set(), "matching_types": set(),
                "review_status": review_status or "Unverified",
            })
            entry["source_groups"].add(group)
            entry["matching_types"].add(matching_type or "")
            if ("context" in (matching_type or "").casefold()
                    or "candidate" in (matching_type or "").casefold()
                    and "sesame mapping" in (matching_type or "").casefold()
                    or key in SOURCE_DEPENDENT_KEYS):
                entry["uncertain"] = True
    return terms


def _ingredients(label: str, matches: list[dict]) -> list[dict]:
    start_match = re.search(r"\bingredients?\s*:", label, re.I)
    if not start_match:
        return []
    start = start_match.end()
    end_match = re.search(
        r"\b(?:contains?\s*:|may\s+contain\b|made\s+in\s*a\s+facility\b|processed\s+in\s+a\s+facility\b)",
        label[start:], re.I,
    )
    end = start + end_match.start() if end_match else len(label)
    pieces = []
    depth = 0
    pos = start
    for i in range(start, end + 1):
        if i < end and label[i] == "(":
            depth += 1
        elif i < end and label[i] == ")":
            depth = max(0, depth - 1)
        if i == end or (label[i] == "," and depth == 0):
            raw = label[pos:i]
            stripped = raw.strip(" \t\n\r.")
            if stripped:
                begin = pos + len(raw) - len(raw.lstrip())
                hits = [m for m in matches if begin <= m["start"] < i]
                levels = [m["level"] for m in hits]
                level = "contains" if "contains" in levels else (
                    "may_contain" if "may_contain" in levels else (
                        "possible" if levels else None))
                pieces.append({"text": stripped, "start": begin, "level": level,
                               "allergens": sorted({m["name"] for m in hits})})
            pos = i + 1
    return pieces


def analyze(label: str, selected: list[str], custom_terms: list[str] | None = None) -> dict:
    reference = _reference_terms()
    selected = list(dict.fromkeys(k for k in selected if k in ALLERGENS or k in reference))
    terms: dict[str, dict[str, dict]] = {}
    for key in selected:
        terms[key] = {a.casefold(): {"uncertain": key in SOURCE_DEPENDENT_KEYS,
                                    "source_groups": set(), "matching_types": set(),
                                    "review_status": "Teammate baseline dictionary"}
                      for a in ALLERGENS.get(key, {}).get("aliases", [])}
        for alias, meta in reference.get(key, {}).items():
            terms[key][alias] = meta
    for term in custom_terms or []:
        term = term.strip()
        if len(term) >= 3:
            terms["custom:" + term.casefold()] = {
                term.casefold(): {"uncertain": False, "source_groups": set(),
                                  "matching_types": set(), "review_status": "User-specified custom term"}
            }
    matches = []
    for key, aliases in terms.items():
        label_name = category_label(key) if not key.startswith("custom:") else key.split(":", 1)[-1].title()
        covered = []
        for alias in sorted(aliases, key=lambda a: (-len(a), a)):
            for m in _term_pattern(alias).finditer(label):
                if any(m.start() >= a and m.end() <= b for a, b in covered):
                    continue
                section = _section_at(label, m.start())
                if section == "free" or re.match(r"\s*[- ]free\b", label[m.end():m.end() + 8], re.I):
                    continue
                if re.search(r"\b(?:no|without)\s*$", label[max(0, m.start() - 20):m.start()], re.I):
                    continue
                if _nondairy(label, m.start(), m.end(), key, alias):
                    continue
                if key == "tree_nuts" and alias == "chestnut" and re.search(
                    r"\bwater\s+$", label[max(0, m.start() - 12):m.start()], re.I
                ):
                    continue
                meta = aliases[alias]
                level = ("may_contain" if section == "may_contain" else
                         "possible" if meta["uncertain"] else "contains")
                matches.append({"start": m.start(), "end": m.end(), "matched_text": m.group(),
                                "key": key, "name": label_name, "level": level,
                                "term": alias, "reference_groups": sorted(meta["source_groups"]),
                                "reference_review_status": meta["review_status"]})
                covered.append((m.start(), m.end()))
    # Fuzzy detection only for digit-bearing OCR artifacts, not ordinary words.
    for key in selected:
        for word in re.finditer(r"(?<!\w)[a-zA-Z][a-zA-Z0-9]{4,}(?!\w)", label):
            w = word.group()
            if not any(c.isdigit() for c in w):
                continue
            if any(m["key"] == key and m["start"] <= word.start() < m["end"] for m in matches):
                continue
            aliases = [a for a in terms[key] if " " not in a and len(a) >= 5]
            if any(SequenceMatcher(None, w.casefold(), a).ratio() >= 0.8 for a in aliases):
                if _section_at(label, word.start()) == "free":
                    continue
                matches.append({"start": word.start(), "end": word.end(), "matched_text": w,
                                "key": key, "name": category_label(key), "level": "possible",
                                "term": w.casefold(), "reference_groups": [],
                                "reference_review_status": "Fuzzy OCR candidate"})
    matches.sort(key=lambda m: (m["start"], -m["end"], m["key"]))
    priority = {"contains": 3, "may_contain": 2, "possible": 1}
    grouped = {}
    for m in matches:
        key = m["key"]
        row = grouped.setdefault(key, {"key": key, "name": m["name"],
                                       "level": m["level"], "terms": [],
                                       "from_original_text": False})
        if priority[m["level"]] > priority[row["level"]]:
            row["level"] = m["level"]
        if m["term"] not in row["terms"]:
            row["terms"].append(m["term"])
    levels = [r["level"] for r in grouped.values()]
    status = ("allergen_found" if "contains" in levels else
              "may_contain" if "may_contain" in levels else
              "possible" if levels else "none_found")
    status_labels = {"allergen_found": "Potential allergen detected",
                     "may_contain": "Possible cross-contact",
                     "possible": "Review possible ingredient/OCR match",
                     "none_found": "No matching allergen detected — review label"}
    return {"status": status, "status_label": status_labels[status],
            "allergens": list(grouped.values()), "matches": matches,
            "ingredients": _ingredients(label, matches), "analyzed_text": label,
            "original_text": label, "disclaimer": DISCLAIMER,
            "review_required": True, "safe_to_eat": None}
