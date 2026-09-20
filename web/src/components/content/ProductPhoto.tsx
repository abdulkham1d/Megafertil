// A client product photo with its responsive variants (web/scripts/images.py writes
// -480 and -768 next to the 1086 px original). `sizes` tells the phone to fetch the
// small file; width/height reserve the box so nothing shifts while it loads.
import type { CSSProperties } from "react";

export type ProductPhotoName = "megafertil-180-front" | "megafertil-180-lifestyle" | "megafertil-45-lifestyle";

const WIDTHS = [480, 768, 1086] as const;
const ORIGINAL = { width: 1086, height: 1448 };

interface ProductPhotoProps {
  name: ProductPhotoName;
  alt: string;
  sizes: string;
  priority?: boolean;
  className?: string;
  style?: CSSProperties;
}

export function productPhotoSrc(name: ProductPhotoName, width: (typeof WIDTHS)[number] = 1086): string {
  return width === 1086 ? `/img/product/${name}.webp` : `/img/product/${name}-${width}.webp`;
}

export function ProductPhoto({ name, alt, sizes, priority = false, className = "", style }: ProductPhotoProps) {
  const srcSet = WIDTHS.map((w) => `${productPhotoSrc(name, w)} ${w}w`).join(", ");
  return (
    <img
      src={productPhotoSrc(name)}
      srcSet={srcSet}
      sizes={sizes}
      alt={alt}
      width={ORIGINAL.width}
      height={ORIGINAL.height}
      loading={priority ? "eager" : "lazy"}
      fetchPriority={priority ? "high" : "auto"}
      decoding={priority ? "sync" : "async"}
      className={className}
      style={style}
    />
  );
}
