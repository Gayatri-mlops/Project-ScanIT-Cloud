"""ScanIT's user-selectable allergen catalog and explicit reference-group mapping.

The nine U.S. major food allergen categories are retained from the teammate's
prototype. Additional categories are opt-in and are NOT clinically verified.
The user's 1,567-row reference database contains overlapping group labels and
context-dependent entries; it is unsafe to treat all 156 groups as validated
allergy categories or to flag all ingredients for every profile.
"""
from __future__ import annotations
import re
from collections import defaultdict
from sqlalchemy import text as sqltext

ALLERGENS = {
    "milk": {"name": "Milk", "aliases": ["milk", "whole milk powder", "skim milk", "whey", "whey protein", "casein", "caseinate", "sodium caseinate", "butter", "cream", "lactalbumin"]},
    "egg": {"name": "Egg", "aliases": ["egg", "eggs", "egg white", "egg yolk", "albumin", "ovalbumin"]},
    "peanut": {"name": "Peanut", "aliases": ["peanut", "peanuts", "peanut butter", "groundnut"]},
    "tree_nuts": {"name": "Tree nuts", "aliases": ["almond", "almonds", "walnut", "walnuts", "cashew", "cashews", "pecan", "pecans", "pistachio", "hazelnut", "macadamia", "brazil nut", "pine nut", "tree nuts"]},
    "soy": {"name": "Soy", "aliases": ["soy", "soya", "soybean", "soybeans", "soy lecithin", "tofu", "tempeh"]},
    "wheat": {"name": "Wheat", "aliases": ["wheat", "wheat flour", "semolina", "durum", "spelt", "farina"]},
    "fish": {"name": "Fish", "aliases": ["fish", "salmon", "tuna", "anchovy", "cod", "sardine", "tilapia"]},
    "shellfish": {"name": "Shellfish", "aliases": ["shellfish", "shrimp", "prawn", "crab", "crab meat", "lobster", "crayfish", "clam", "oyster", "mussel", "scallop", "squid", "octopus"]},
    "sesame": {"name": "Sesame", "aliases": ["sesame", "sesame seed", "sesame seeds", "tahini", "sesame oil"]},
    "mustard": {"name": "Mustard (additional)", "aliases": ["mustard", "mustard seed"]},
    "celery": {"name": "Celery (additional)", "aliases": ["celery", "celeriac", "celery seed"]},
    "lupin": {"name": "Lupin (additional)", "aliases": ["lupin", "lupine", "lupin flour"]},
    "honey": {"name": "Honey (additional)", "aliases": ["honey"]},
    "gelatin": {"name": "Gelatin — source review", "aliases": ["gelatin", "gelatine"]},
    "corn": {"name": "Corn (additional)", "aliases": ["corn", "corn flour", "cornmeal", "maize"]},
    "buckwheat": {"name": "Buckwheat (additional)", "aliases": ["buckwheat", "buckwheat flour", "kasha buckwheat"]},
}

MAJOR = {"milk", "egg", "peanut", "tree_nuts", "soy", "wheat", "fish", "shellfish", "sesame"}

# Extra groups are deliberately specific. Generic/uncertain source categories
# remain searchable in the database but are not automatic allergy profile options.
EXTRA_GROUP_KEYS = {
    "Bee-derived ingredients": "bee_products",
    "Bee-derived products": "bee_products",
    "Alpha-gal / mammalian meat (context-dependent)": "alpha_gal",
    "Alpha-gal / mammalian-derived ingredient review": "alpha_gal",
    "Other - alpha gal context": "alpha_gal",
    "Fungi / yeast (reported triggers)": "yeast_fungi",
    "Other - yeast and fungi": "yeast_fungi",
    "Sulfites (sensitivity, not IgE food allergy)": "sulfites",
    "Sulphites sensitivity": "sulfites",
    "Meat - mammalian": "meat_mammalian",
    "Meat - poultry": "meat_poultry",
    "Insects / insect protein": "insect_protein",
    "Fruit - citrus": "food_citrus",
    "Fish gelatin": "gelatin",
    "Bovine gelatin": "gelatin",
    "Porcine gelatin": "gelatin",
    "Collagen (source-specific review)": "collagen",
}

SOURCE_DEPENDENT_KEYS = {"gelatin", "collagen", "alpha_gal", "bee_products", "sulfites", "yeast_fungi"}


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_")


def group_to_keys(group: str) -> set[str]:
    """Map explicit reference groups, never substring-match arbitrary group names."""
    g = group.strip()
    low = g.casefold()
    major = {"milk": "milk", "egg": "egg", "peanut": "peanut", "soy": "soy", "wheat": "wheat", "fish": "fish", "sesame": "sesame",
             "mustard": "mustard", "celery": "celery", "lupin": "lupin", "honey": "honey", "corn": "corn", "buckwheat": "buckwheat"}
    if low in major: return {major[low]}
    if low.startswith("tree nut -") or low == "tree nuts": return {"tree_nuts"}
    if low in {"crustacean shellfish", "crab", "shrimp", "prawn", "lobster", "crayfish", "crawfish", "molluscs", "molluscan shellfish", "mollusks", "shellfish"}:
        return {"shellfish"}
    if low.startswith("gelatin"):
        return {"gelatin"}
    if g in EXTRA_GROUP_KEYS: return {EXTRA_GROUP_KEYS[g]}
    food = re.fullmatch(r"(.+?) \((fruit|vegetable) allergy\)", g, re.I)
    if food:
        key = _slug(food.group(1))
        return {key if key in {"celery", "corn"} else f"food_{key}"}
    fruit = re.fullmatch(r"Fruit - (apple|avocado|banana|coconut|kiwi|mango|peach|strawberry)", g, re.I)
    if fruit: return {f"food_{_slug(fruit.group(1))}"}
    seed = re.fullmatch(r"Seeds - (chia|flax|hemp|poppy|pumpkin|sunflower)", g, re.I)
    if seed: return {f"seed_{_slug(seed.group(1))}"}
    legume = re.fullmatch(r"Legumes - (beans|chickpea|lentil|pea)", g, re.I)
    if legume: return {f"legume_{_slug(legume.group(1))}"}
    grain = re.fullmatch(r"Gluten grains - (barley|oats|rye)", g, re.I)
    if grain: return {f"grain_{_slug(grain.group(1))}"}
    return set()


def category_label(key: str) -> str:
    if key in ALLERGENS: return ALLERGENS[key]["name"]
    special = {"bee_products": "Bee-derived products", "alpha_gal": "Alpha-gal / mammalian sources (review)",
               "yeast_fungi": "Yeast / fungi (review)", "sulfites": "Sulfites sensitivity (not necessarily allergy)",
               "meat_mammalian": "Mammalian meat", "meat_poultry": "Poultry", "insect_protein": "Insect protein",
               "collagen": "Collagen — source review"}
    if key in special: return special[key]
    if key.startswith("food_"): return key[5:].replace("_", " ").title()
    if key.startswith("seed_"): return key[5:].replace("_", " ").title() + " seed"
    if key.startswith("legume_"): return key[7:].replace("_", " ").title()
    if key.startswith("grain_"): return key[6:].replace("_", " ").title()
    return key.replace("_", " ").title()


def category_family(key: str) -> str:
    if key in MAJOR: return "U.S. major allergens"
    if key.startswith("food_"): return "Individual fruits and vegetables"
    if key.startswith(("seed_", "legume_", "grain_")): return "Seeds, legumes and grains"
    return "Additional — review required"


def catalog_for_db(db) -> list[dict]:
    """Expose specific optional categories only if backed by actual database rows."""
    groups = db.execute(sqltext("SELECT ingredient_alias, allergen_group FROM allergen_reference")).all()
    examples: dict[str, set[str]] = defaultdict(set)
    for alias, group in groups:
        if not alias or not group: continue
        for key in group_to_keys(group):
            if len(examples[key]) < 6: examples[key].add(alias)
    keys = list(ALLERGENS) + sorted(set(examples) - set(ALLERGENS), key=lambda k: (category_family(k), category_label(k)))
    result = []
    for key in keys:
        fallback = ALLERGENS.get(key, {}).get("aliases", [])
        terms = list(sorted(examples.get(key, set()), key=lambda s: (len(s), s.casefold())))[:4] or fallback[:4]
        result.append({"key": key, "name": category_label(key), "category": category_family(key),
                       "example_terms": terms, "unverified": True,
                       "review_note": "Additional categories and reference aliases require expert review."})
    return result
