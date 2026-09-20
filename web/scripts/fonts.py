"""Build the site's font files (src/fonts/) from the installed @fontsource-variable packages.

Both faces are SIL OFL 1.1 without a Reserved Font Name, so subset/instanced copies may
keep the family name; the OFL text ships next to the output (src/fonts/LICENSE-*.txt).

* Piazzolla (display): static instance at weight 500 (the only display weight used).
* Onest (text): variable, wght axis narrowed to 400-700.
* One file per script as in the packages (latin, cyrillic), each cut to the glyphs the
  site can show: Latin + Latin-1 Supplement, Uzbek apostrophes (U+02BB, U+02BC),
  typographic punctuation, Russian and Uzbek Cyrillic, the No. sign. Nothing else.

It also prints the size-adjust / ascent / descent overrides for the metric-matched local
fallbacks declared in src/fonts.css (Georgia, Times New Roman, Segoe UI, Arial), averaged
over the characters of src/i18n/*.json, so a copy change can refresh them.

Requires fontTools and brotli (dev machine only, like Pillow for images.py):
    python web/scripts/fonts.py
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ROOT / "node_modules" / "@fontsource-variable"
OUT = ROOT / "src" / "fonts"

UNICODES = (
    "U+0020-007E,U+00A0-00FF,"  # Basic Latin, Latin-1 Supplement (ru/uz names, ©, ®, «»)
    "U+0131,U+02BB-02BC,"  # dotless i, Uzbek apostrophes
    "U+2013-2014,U+2018-201E,U+2022,U+2026,U+2116,U+2122,"  # dashes, quotes, bullet, ellipsis, No.
    "U+0400-045F,U+0490-0491,U+04B0-04B1,U+04D8-04D9,U+04E8-04E9"  # Cyrillic incl. Uzbek letters
)

FACES = (
    # family, output stem, axis limits (static value or (min, max))
    ("piazzolla", "piazzolla-display", {"wght": 500}),
    ("onest", "onest-text", {"wght": (400, 700)}),
)
SCRIPTS = ("latin", "cyrillic")
LATIN_CHECK = (0x02BB, 0x02BC, 0x2014, 0x00AE)  # Uzbek apostrophes, em dash, registered sign
CYRILLIC_CHECK = (0x0401, 0x0451, 0x2116, 0x040E)  # Yo, yo, No. sign, short U
FALLBACKS = {
    "piazzolla-display": ("georgia.ttf", "times.ttf"),
    "onest-text": ("segoeui.ttf", "arial.ttf"),
}
WINDOWS_FONTS = Path("C:/Windows/Fonts")


def build(package: str, script: str, stem: str, axes: dict) -> Path:
    font = TTFont(PACKAGES / package / "files" / f"{package}-{script}-wght-normal.woff2")
    font = instancer.instantiateVariableFont(font, axes, inplace=False, updateFontNames=False)
    options = subset.Options()
    options.flavor = "woff2"
    options.unicodes = subset.parse_unicodes(UNICODES)
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.notdef_outline = True
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=options.unicodes)
    subsetter.subset(font)
    target = OUT / f"{stem}-{script}.woff2"
    font.flavor = "woff2"
    font.save(target)
    return target


def site_text() -> str:
    """Every string of both locales: the corpus the average advance width is taken over."""
    out: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        elif isinstance(node, str):
            out.append(node)

    for locale in ("ru", "uz"):
        walk(json.loads((ROOT / "src" / "i18n" / f"{locale}.json").read_text(encoding="utf-8")))
    return " ".join(out)


def average_advance(fonts: list[TTFont], text: str) -> float:
    total = count = 0.0
    for font in fonts:
        upem = font["head"].unitsPerEm
        cmap = font.getBestCmap()
        hmtx = font["hmtx"]
        for char in text:
            glyph = cmap.get(ord(char))
            if glyph is not None:
                total += hmtx[glyph][0] / upem
                count += 1
    return total / count


def vertical_metrics(font: TTFont) -> tuple[float, float, float]:
    upem = font["head"].unitsPerEm
    os2 = font["OS/2"]
    if os2.fsSelection & (1 << 7):  # USE_TYPO_METRICS
        return os2.sTypoAscender / upem, abs(os2.sTypoDescender) / upem, os2.sTypoLineGap / upem
    hhea = font["hhea"]
    return hhea.ascent / upem, abs(hhea.descent) / upem, hhea.lineGap / upem


def report_fallbacks(text: str) -> None:
    for stem, fallbacks in FALLBACKS.items():
        web_fonts = [TTFont(OUT / f"{stem}-{script}.woff2") for script in SCRIPTS]
        web_avg = average_advance(web_fonts, text)
        ascent, descent, gap = vertical_metrics(web_fonts[0])
        for name in fallbacks:
            path = WINDOWS_FONTS / name
            if not path.exists():
                print(f"  {name}: not installed, skipped")
                continue
            size_adjust = web_avg / average_advance([TTFont(path)], text)
            overrides = {
                "size-adjust": size_adjust,
                "ascent-override": ascent / size_adjust,
                "descent-override": descent / size_adjust,
                "line-gap-override": gap / size_adjust,
            }
            values = "; ".join(f"{key} {value * 100:.2f}%" for key, value in overrides.items())
            print(f"  {stem} over {name}: {values}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for package, stem, axes in FACES:
        shutil.copy(PACKAGES / package / "LICENSE", OUT / f"LICENSE-{package}.txt")
        for script in SCRIPTS:
            target = build(package, script, stem, axes)
            cmap = TTFont(target).getBestCmap()
            wanted = LATIN_CHECK if script == "latin" else CYRILLIC_CHECK
            missing = [hex(c) for c in wanted if c not in cmap]
            size_kb = target.stat().st_size // 1024
            print(f"{target.name}: {size_kb} kB, {len(cmap)} glyphs, missing {missing or 'none'}")
    print("fallback overrides for src/fonts.css:")
    report_fallbacks(site_text())


if __name__ == "__main__":
    main()
