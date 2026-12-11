import type { Metadata } from "next";
import BlogArticleClient from "./blog-article-client";

export const dynamic = "force-dynamic";
const siteBase = (process.env.NEXT_PUBLIC_SITE_URL || "http://127.0.0.1:3000").replace(/\/$/, "");
const backendBase = (process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
type Post = { title: string; slug: string; excerpt: string; meta_title: string; meta_description: string; cover_image: string };
async function loadPost(slug: string): Promise<Post | null> {
  try { const response = await fetch(`${backendBase}/api/v1/public/blog/${encodeURIComponent(slug)}`, { cache: "no-store" }); if (!response.ok) return null; return await response.json() as Post; } catch { return null; }
}
export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params; const post = await loadPost(slug);
  if (!post) return { title: "Article introuvable", robots: { index: false, follow: false } };
  const title = post.meta_title || post.title; const description = post.meta_description || post.excerpt; const url = `${siteBase}/blog/${post.slug}`;
  const image = post.cover_image?.startsWith("http") ? post.cover_image : post.cover_image ? `${siteBase}${post.cover_image}` : `${siteBase}/logo.svg`;
  return { title, description, alternates: { canonical: url }, openGraph: { type: "article", url, title, description, images: [{ url: image, alt: post.title }] }, twitter: { card: "summary_large_image", title, description, images: [image] } };
}
export default async function BlogArticlePage({ params }: { params: Promise<{ slug: string }> }) { const { slug } = await params; return <BlogArticleClient slug={slug} />; }
