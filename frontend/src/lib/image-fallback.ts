import type { SyntheticEvent } from "react";

/** Keep a broken third-party image from rendering as a broken-image icon. */
export function onCatalogImageError(event: SyntheticEvent<HTMLImageElement>) {
  const image = event.currentTarget;
  if (image.dataset.fallbackApplied === "true") return;
  image.dataset.fallbackApplied = "true";
  image.src = "/product-placeholder.svg";
}
