"use client";

import type { Product } from "@/types";
import { ProductCard } from "./product-card";
import { useLocale } from "@/providers/locale-provider";

export function ProductGrid({ products, empty }: { products: Product[]; empty?: string; }) {
  const { tKey } = useLocale();
  if (!products.length) return <div className="empty-state"><h2>{empty || tKey("store.components.product_grid.no_products_are_currently_available")}</h2><p>{tKey("store.components.product_grid.try_changing_your_search_or")}</p></div>;
  return <div className="product-grid">{products.map(product => <ProductCard key={product.id} product={product} />)}</div>;
}
