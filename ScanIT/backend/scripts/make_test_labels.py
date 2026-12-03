"""Generate synthetic ingredient-label photos for OCR testing.

    python scripts/make_test_labels.py          # writes tests/fixtures/labels/*.jpg

Each label has a "clean" version and a "phone" version (rotated, blurred, uneven light, JPEG noise)
to roughly mimic a handheld photo. Real label photos taken by the team are still the real test —
put them in tests/fixtures/labels/real/ (own photos only; don't commit others' photos without permission).
"""
from __future__ import annotations

import random
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "labels"

LABELS = {
    "chocolate_bar": (
        "INGREDIENTS: Sugar, Cocoa butter, Whole milk powder, Chocolate liquor, Whey protein, "
        "Soy lecithin (emulsifier), Vanilla extract.",
        "CONTAINS: MILK, SOY. May contain traces of peanuts and almonds.",
    ),
    "granola": (
        "INGREDIENTS: Whole grain rolled oats, Cane sugar, Sunflower oil, Rice flour, Honey, "
        "Sesame seeds, Salt, Natural flavor, Mixed tocopherols.",
        "Made in a facility that also processes wheat, egg and tree nuts.",
    ),
    "crackers": (
        "INGREDIENTS: Enriched flour (wheat flour, niacin, reduced iron, thiamine), Vegetable oil, "
        "Sodium caseinate, Salt, Yeast, Malted barley flour, Baking soda.",
        "CONTAINS: WHEAT, MILK.",
    ),
}


def font(size: int, bold: bool = False):
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default(size)


def render(ingredients: str, statement: str) -> Image.Image:
    w, margin = 1100, 50
    body, bold = font(34), font(34, bold=True)
    lines = textwrap.wrap(ingredients, 52)
    stmt_lines = textwrap.wrap(statement, 52)
    h = margin * 2 + 46 * (len(lines) + len(stmt_lines)) + 30
    img = Image.new("RGB", (w, h), (250, 248, 240))
    d = ImageDraw.Draw(img)
    d.rectangle([10, 10, w - 10, h - 10], outline=(30, 30, 30), width=3)
    y = margin
    for line in lines:
        d.text((margin, y), line, fill=(20, 20, 20), font=body)
        y += 46
    y += 30
    for line in stmt_lines:
        d.text((margin, y), line, fill=(20, 20, 20), font=bold)
        y += 46
    return img


def phoneify(img: Image.Image, seed: int) -> Image.Image:
    rnd = random.Random(seed)
    bg = Image.new("RGB", (img.width + 300, img.height + 300), (120, 110, 95))
    bg.paste(img, (150, 150))
    out = bg.rotate(rnd.uniform(-4, 4), resample=Image.BICUBIC, expand=False, fillcolor=(120, 110, 95))
    # uneven lighting: darken toward one corner
    shade = Image.linear_gradient("L").resize(out.size).rotate(rnd.choice([0, 90, 180, 270]))
    out = Image.composite(out, Image.new("RGB", out.size, (60, 55, 50)), shade.point(lambda p: 150 + p * 105 // 255))
    out = out.filter(ImageFilter.GaussianBlur(1.1))
    return out.resize((out.width * 3 // 4, out.height * 3 // 4))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for i, (name, (ing, stmt)) in enumerate(LABELS.items()):
        clean = render(ing, stmt)
        clean.save(OUT / f"{name}_clean.jpg", quality=92)
        phoneify(clean, i).save(OUT / f"{name}_phone.jpg", quality=70)
        (OUT / f"{name}.txt").write_text(f"{ing}\n{stmt}\n")
    print(f"wrote {len(LABELS) * 2} images to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
