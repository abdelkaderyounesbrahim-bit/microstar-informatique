import type { MetadataRoute } from "next";

export const dynamic = "force-dynamic";

type SeoIndex = {
  products?: { slug: string; updated_at?: string | null }[];
  categories?: string[];
  brands?: string[];
  blog?: { slug: string; updated_at?: string | null }[];
};

function safeDate(value?: string | null): Date {
  if (!value) return new Date();
  const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value) ? value : `${value}Z`;
  const parsed = new Date(normalized);
  return Number.isNaN(parsed.getTime()) ? new Date() : parsed;
}

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const base = (process.env.NEXT_PUBLIC_SITE_URL || "http://127.0.0.1:3000").replace(/\/$/, "");
  const backend = (process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
  const now = new Date();
  let index: SeoIndex = {};

  try {
    const response = await fetch(`${backend}/api/v1/public/seo-index`, {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (response.ok) index = await response.json() as SeoIndex;
  } catch {
    // Keep a useful base sitemap during temporary API outages.
  }

  const urls: MetadataRoute.Sitemap = [
    { url: base, lastModified: now, changeFrequency: "daily", priority: 1 },
    { url: `${base}/products`, lastModified: now, changeFrequency: "daily", priority: 0.9 },
    { url: `${base}/promotions`, lastModified: now, changeFrequency: "daily", priority: 0.8 },
    { url: `${base}/blog`, lastModified: now, changeFrequency: "weekly", priority: 0.7 },
    { url: `${base}/ordinateurs-portables-tiaret`, lastModified: now, changeFrequency: "weekly", priority: 0.8 },
  ];

  for (const product of index.products || []) {
    if (!product.slug) continue;
    urls.push({ url: `${base}/product/${encodeURIComponent(product.slug)}`, lastModified: safeDate(product.updated_at), changeFrequency: "weekly", priority: 0.75 });
  }
  for (const slug of index.categories || []) {
    if (!slug) continue;
    urls.push({ url: `${base}/categories/${encodeURIComponent(slug)}`, lastModified: now, changeFrequency: "weekly", priority: 0.65 });
  }
  for (const brand of index.brands || []) {
    if (!brand) continue;
    urls.push({ url: `${base}/brands/${encodeURIComponent(brand)}`, lastModified: now, changeFrequency: "weekly", priority: 0.6 });
  }
  for (const post of index.blog || []) {
    if (!post.slug) continue;
    urls.push({ url: `${base}/blog/${encodeURIComponent(post.slug)}`, lastModified: safeDate(post.updated_at), changeFrequency: "monthly", priority: 0.6 });
  }

  const unique = new Map<string, MetadataRoute.Sitemap[number]>();
  for (const entry of urls) unique.set(entry.url, entry);
  return [...unique.values()];
}
