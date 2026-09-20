// Preload of the page's LCP photo so the browser fetches it before the CSS/JS pipeline
// discovers the <img> (Lighthouse "load delay"). React 19's resource API emits one
// <link rel="preload"> in <head> (rendering the link ourselves got hoisted twice).
import { preload } from "react-dom";
import { productPhotoSrc, type ProductPhotoName } from "#src/components/content/ProductPhoto";

interface PreloadImageProps {
  name: ProductPhotoName;
  sizes: string;
}

export function PreloadImage({ name, sizes }: PreloadImageProps) {
  const srcSet = ([480, 768, 1086] as const).map((w) => `${productPhotoSrc(name, w)} ${w}w`).join(", ");
  preload(productPhotoSrc(name), { as: "image", imageSrcSet: srcSet, imageSizes: sizes, fetchPriority: "high" });
  return null;
}
