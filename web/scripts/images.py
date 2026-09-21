"""Derive the site's image variants from the client's product photos (Pillow only):

* responsive widths of every photo in public/img/product (480, 768 px, WebP q80) next
  to the 1086 px originals, referenced by <img srcSet>;
* the crops the two heroes display (4:3; also 1:1 for the product page's desktop hero)
  at 480 / 768 / 1086 px, so a phone never downloads the tall original for a 4:3 box
  (`<name>-4x3-<w>.webp`, `<name>-1x1-<w>.webp`), cut around each photo's focal point;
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
CROP_WIDTHS = (480, 768, 1086)
CROPS = {"4x3": 4 / 3, "1x1": 1.0}
# the crops each hero displays, and the photo's vertical focal point (0 = top, 1 = bottom)
HERO_CROPS = {
    "megafertil-180-front": (("4x3", "1x1"), 0.5),  # product hero: 4:3 on phones, 1:1 from md
    "megafertil-180-lifestyle": (("4x3",), 0.45),  # home hero
}


def responsive_variants() -> list[Path]:
    written: list[Path] = []
    for source in sorted(PRODUCT_DIR.glob("*.webp")):
        derived = any(source.stem.endswith(f"-{w}") for w in WIDTHS)
        if derived or any(f"-{c}-" in source.stem for c in CROPS):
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


def crop_box(width: int, height: int, ratio: float, focus: float) -> tuple[int, int, int, int]:
    """The largest box of the given aspect ratio inside width x height, its centre at `focus`."""
    if width / height > ratio:  # too wide: trim the sides
        new_w = round(height * ratio)
        left = (width - new_w) // 2
        return (left, 0, left + new_w, height)
    new_h = round(width / ratio)
    top = min(max(0, round(height * focus - new_h / 2)), height - new_h)
    return (0, top, width, top + new_h)


def hero_crops() -> list[Path]:
    written: list[Path] = []
    for name, (crops, focus) in HERO_CROPS.items():
        with Image.open(PRODUCT_DIR / f"{name}.webp") as im:
            for crop in crops:
                cropped = im.crop(crop_box(im.width, im.height, CROPS[crop], focus))
                for width in CROP_WIDTHS:
                    height = round(width / CROPS[crop])
                    target = PRODUCT_DIR / f"{name}-{crop}-{width}.webp"
                    resized = cropped.resize((width, height), Image.LANCZOS)
                    resized.save(target, "WEBP", quality=80, method=6)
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
        og = im.crop(box).resize(size, Image.LANCZOS).convert("RGB")
        og.save(OG_PATH, "JPEG", quality=85, optimize=True, progressive=True)
    return OG_PATH


if __name__ == "__main__":
    for path in responsive_variants():
        print("wrote", path.relative_to(ROOT))
    for path in hero_crops():
        print("wrote", path.relative_to(ROOT))
    print("wrote", og_image().relative_to(ROOT))
