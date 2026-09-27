// Renders the brand mark (web/public/favicon.svg) to the raster icons the site serves:
//   favicon.ico           16, 32 and 48 px PNGs in an ICO container (browsers without SVG icons)
//   apple-touch-icon.png  180 px, full bleed: iOS rounds the corners itself and paints
//                         transparent ones black, so the mark's own background fills the square
//   logo-512.png          512 px, the mark as drawn (Organization / publisher logo in JSON-LD)
// Playwright's Chromium rasterises the SVG at each size (no image library needed).
//   node web/scripts/icons.mjs
import { chromium } from "@playwright/test";
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const PUBLIC = join(dirname(fileURLToPath(import.meta.url)), "..", "public");
const svg = readFileSync(join(PUBLIC, "favicon.svg"), "utf8");
const markBackground = svg.match(/<rect[^>]*\bfill="([^"]+)"/)?.[1];
if (!markBackground) throw new Error("favicon.svg: no background <rect fill> found");
const src = `data:image/svg+xml;base64,${Buffer.from(svg).toString("base64")}`;

/** PNG of the mark at size x size; transparent outside the mark unless a background is given. */
async function render(page, size, background) {
  await page.setViewportSize({ width: size, height: size });
  await page.setContent(
    `<!doctype html><body style="margin:0;background:${background ?? "transparent"}">` +
      `<img src="${src}" width="${size}" height="${size}" style="display:block"></body>`,
  );
  return page.screenshot({ omitBackground: !background, clip: { x: 0, y: 0, width: size, height: size } });
}

/** ICO container: ICONDIR, one 16-byte ICONDIRENTRY per image, then the PNG payloads. */
function icoOf(images) {
  const header = Buffer.alloc(6);
  header.writeUInt16LE(0, 0); // reserved
  header.writeUInt16LE(1, 2); // type 1 = icon
  header.writeUInt16LE(images.length, 4);
  const offsets = images.reduce((acc, { png }) => [...acc, acc[acc.length - 1] + png.length], [6 + 16 * images.length]);
  const entries = images.map(({ size, png }, i) => {
    const entry = Buffer.alloc(16);
    entry[0] = size >= 256 ? 0 : size; // width (0 means 256)
    entry[1] = size >= 256 ? 0 : size; // height
    entry.writeUInt16LE(1, 4); // colour planes
    entry.writeUInt16LE(32, 6); // bits per pixel
    entry.writeUInt32LE(png.length, 8);
    entry.writeUInt32LE(offsets[i], 12);
    return entry;
  });
  return Buffer.concat([header, ...entries, ...images.map(({ png }) => png)]);
}

const browser = await chromium.launch();
try {
  const page = await browser.newPage({ deviceScaleFactor: 1 });
  const ico = [];
  for (const size of [16, 32, 48]) ico.push({ size, png: await render(page, size) });
  writeFileSync(join(PUBLIC, "favicon.ico"), icoOf(ico));
  writeFileSync(join(PUBLIC, "apple-touch-icon.png"), await render(page, 180, markBackground));
  writeFileSync(join(PUBLIC, "logo-512.png"), await render(page, 512));
  console.log("wrote favicon.ico (16/32/48), apple-touch-icon.png (180), logo-512.png (512) to", PUBLIC);
} finally {
  await browser.close();
}
