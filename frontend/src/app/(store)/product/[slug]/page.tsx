import type { Metadata } from "next";
import ProductDetailClient from "./product-detail-client";

export const dynamic = "force-dynamic";

const siteBase = (process.env.NEXT_PUBLIC_SITE_URL || "http://127.0.0.1:3000").replace(/\/$/, "");
const backendBase = (process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

type ProductSeo = { product?: { name: string; slug: string; seo_title?: string; seo_description?: string; short_description?: string; description?: string; image_url?: string; brand?: string; price?: string } };

async function loadProduct(slug: string): Promise<ProductSeo["product"] | null> {
  try {
    const response = await fetch(`${backendBase}/api/v1/public/products/${encodeURIComponent(slug)}?lang=en`, { cache: "no-store" });
    if (!response.ok) return null;
    const data = await response.json() as ProductSeo;
    return data.product || null;
  } catch {
    return null;
  }
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const product = await loadProduct(slug);
  if (!product) return { title: "Product not found", robots: { index: false, follow: false } };
  const title = product.seo_title || product.name;
  const description = product.seo_description || product.short_description || product.description || `${product.name} at MICROSTAR INFORMATIQUE in Tiaret.`;
  const url = `${siteBase}/product/${product.slug}`;
  const image = product.image_url?.startsWith("http") ? product.image_url : product.image_url ? `${siteBase}${product.image_url}` : `${siteBase}/logo.svg`;
  return {
    title,
    description,
    alternates: { canonical: url },
    openGraph: { type: "website", url, title, description, images: [{ url: image, alt: product.name }] },
    twitter: { card: "summary_large_image", title, description, images: [image] },
  };
}

export default async function ProductDetailPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return <ProductDetailClient slug={slug} />;
}
