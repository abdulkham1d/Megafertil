# Website assets

Rule (TZ §8, CLAUDE.md rule 7): nothing that builds trust is generated. Product photos,
certificates, documents, doctors, patients, reviews and "before/after" come from the
client only. Generated visuals are decorative and are listed here with their prompt.

## Client assets (real)

| File | What | Source |
|---|---|---|
| `public/img/product/megafertil-180-front.webp` | 180-capsule box, front, 1086×1448 | owner, 2026-09-20 |
| `public/img/product/megafertil-180-lifestyle.webp` | 180-capsule box on a table, 1086×1448 | owner, 2026-09-20 |
| `public/img/product/megafertil-45-lifestyle.webp` | 45-capsule box on a table, 1086×1448 | owner, 2026-09-20 |

## Generated placeholders (decorative only)

None yet. Any file added under `public/img/placeholders/` gets a row: file, purpose,
tool, prompt, "replace with client asset: yes/no".

## Still needed from the client

- certificates / registration documents (scans) — TZ §7.10, §8
- product video — TZ §7.9 (self-hosted MP4; no YouTube embed without an owner decision)
- verified reviews and real customer stories — TZ §7.11–12 (entered in admin, shown only when `verified`)
- 1200×630 social preview image is derived from the front photo (`public/img/og.jpg`)

## Design iteration 2026-09-21

No generated visuals were added. The three client photos carry the hero, the audience block, the trust band and the photo grid; decorative Higgsfield textures remain an option the owner asks for explicitly, listed here with their prompt when made.

## Design pass 2 (2026-09-21)

Still no generated visuals. Typefaces: Piazzolla and Onest (SIL OFL 1.1, no Reserved
Font Name), subset and instanced by `scripts/fonts.py` into `src/fonts/` with the OFL
texts beside them (`LICENSE-piazzolla.txt`, `LICENSE-onest.txt`).
