// Preload of the page's LCP photo so the browser fetches it before the CSS/JS pipeline
// discovers the <img> (Lighthouse "load delay"). React 19's resource API emits one
// <link rel="preload"> in <head> (rendering the link ourselves got hoisted twice).
// With `desktopCrop` two media-scoped preloads are emitted, mirroring the <picture>.
import { preload } from "react-dom";
import { DESKTOP_MEDIA, productPhotoSrc, productPhotoSrcSet, type PhotoCrop, type ProductPhotoName } from "#src/components/content/ProductPhoto";

interface PreloadImageProps {
  name: ProductPhotoName;
  sizes: string;
  crop?: PhotoCrop;
  desktopCrop?: PhotoCrop;
}

export function PreloadImage({ name, sizes, crop, desktopCrop }: PreloadImageProps) {
  const split = desktopCrop !== undefined && desktopCrop !== crop;
  preload(productPhotoSrc(name, 1086, crop), {
    as: "image",
    imageSrcSet: productPhotoSrcSet(name, crop),
    imageSizes: sizes,
    fetchPriority: "high",
    ...(split ? { media: "(max-width: 767px)" } : {}),
  });
  if (split) {
    preload(productPhotoSrc(name, 1086, desktopCrop), { as: "image", imageSrcSet: productPhotoSrcSet(name, desktopCrop), imageSizes: sizes, fetchPriority: "high", media: DESKTOP_MEDIA });
  }
  return null;
}
