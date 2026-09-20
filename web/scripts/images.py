"""Derive the site's image variants from the client's product photos (Pillow only):

* responsive widths of every photo in public/img/product (480, 768 px, WebP q80) next
  to the 1086 px originals, referenced by <img srcSet>;
* public/img/og.jpg, the 1200x630 Open Graph image (centre-cropped lifestyle shot).

Re-run after the client supplies new photos:  python web/scripts/images.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PRODUCT_DIR = ROOT / "public" / "img" / "product"
OG_PATH = ROOT / "public" / "img" / "og.jpg"
OG_SOURCE = PRODUCT_DIR / "megafertil-180-lifestyle.webp"
WIDTHS = (480, 768)


def responsive_variants() -> list[Path]:
    written: list[Path] = []
    for source in sorted(PRODUCT_DIR.glob("*.webp")):
        if any(source.stem.endswith(f"-{w}") for w in WIDTHS):
            continue
        with Image.open(source) as im:
            for width in WIDTHS:
                if width >= im.width:
                    continue
                height = round(im.height * width / im.width)
                target = source.with_name(f"{source.stem}-{width}.webp")
                im.resize((width, height), Image.LANCZOS).save(target, "WEBP", quality=80, method=6)
                written.append(target)
    return written


def og_image(size: tuple[int, int] = (1200, 630)) -> Path:
    with Image.open(OG_SOURCE) as im:
        target_ratio = size[0] / size[1]
        ratio = im.width / im.height
        if ratio > target_ratio:  # too wide: crop the sides
            new_w = round(im.height * target_ratio)
            left = (im.width - new_w) // 2
            box = (left, 0, left + new_w, im.height)
        else:  # too tall: crop top/bottom, keep the pack (slightly above centre)
            new_h = round(im.width / target_ratio)
            top = max(0, round((im.height - new_h) * 0.62))
            box = (0, top, im.width, top + new_h)
        im.crop(box).resize(size, Image.LANCZOS).convert("RGB").save(OG_PATH, "JPEG", quality=85, optimize=True, progressive=True)
    return OG_PATH


if __name__ == "__main__":
    for path in responsive_variants():
        print("wrote", path.relative_to(ROOT))
    print("wrote", og_image().relative_to(ROOT))
