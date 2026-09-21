// A client product photo with its responsive variants (web/scripts/images.py writes
// -480 and -768 next to the 1086 px original, plus 4:3 and 1:1 crops of each). `sizes`
// tells the phone to fetch the small file; width/height reserve the box so nothing
// shifts while it loads. A hero asks for the crop it displays so a phone never
// downloads the tall original for a 4:3 box; `desktopCrop` swaps the crop from md up.
import type { CSSProperties } from "react";

export type ProductPhotoName = "megafertil-180-front" | "megafertil-180-lifestyle" | "megafertil-45-lifestyle";
export type PhotoCrop = "4x3" | "1x1";

const WIDTHS = [480, 768, 1086] as const;
const ORIGINAL = { width: 1086, height: 1448 };
const RATIO: Record<PhotoCrop, number> = { "4x3": 4 / 3, "1x1": 1 };
export const DESKTOP_MEDIA = "(min-width: 768px)";

interface ProductPhotoProps {
  name: ProductPhotoName;
  alt: string;
  sizes: string;
  crop?: PhotoCrop;
  desktopCrop?: PhotoCrop;
  priority?: boolean;
  className?: string;
  style?: CSSProperties;
}

export function productPhotoSrc(name: ProductPhotoName, width: (typeof WIDTHS)[number] = 1086, crop?: PhotoCrop): string {
  if (crop) return `/img/product/${name}-${crop}-${width}.webp`;
  return width === 1086 ? `/img/product/${name}.webp` : `/img/product/${name}-${width}.webp`;
}

export function productPhotoSrcSet(name: ProductPhotoName, crop?: PhotoCrop): string {
  return WIDTHS.map((w) => `${productPhotoSrc(name, w, crop)} ${w}w`).join(", ");
}

function box(crop?: PhotoCrop): { width: number; height: number } {
  return crop ? { width: ORIGINAL.width, height: Math.round(ORIGINAL.width / RATIO[crop]) } : ORIGINAL;
}

export function ProductPhoto({ name, alt, sizes, crop, desktopCrop, priority = false, className = "", style }: ProductPhotoProps) {
  const img = (
    <img
      src={productPhotoSrc(name, 1086, crop)}
      srcSet={productPhotoSrcSet(name, crop)}
      sizes={sizes}
      alt={alt}
      width={box(crop).width}
      height={box(crop).height}
      loading={priority ? "eager" : "lazy"}
      fetchPriority={priority ? "high" : "auto"}
      decoding={priority ? "sync" : "async"}
      className={className}
      style={style}
    />
  );
  if (!desktopCrop || desktopCrop === crop) return img;
  return (
    <picture>
      <source media={DESKTOP_MEDIA} srcSet={productPhotoSrcSet(name, desktopCrop)} sizes={sizes} width={box(desktopCrop).width} height={box(desktopCrop).height} />
      {img}
    </picture>
  );
}
