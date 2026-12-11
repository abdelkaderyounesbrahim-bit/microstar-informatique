"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { onCatalogImageError } from "@/lib/image-fallback";
import { serializeJsonLd } from "@/lib/seo";
import { useLocale } from "@/providers/locale-provider";
import type { BlogPost } from "@/types";

export default function BlogArticleClient({ slug }: { slug: string }) {
  const { tKey } = useLocale();
  const [post, setPost] = useState<BlogPost | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { const controller = new AbortController(); api<BlogPost>(`/public/blog/${encodeURIComponent(slug)}`, { signal: controller.signal }).then(setPost).catch(() => { if (!controller.signal.aborted) setError(tKey("store.blog.detail.blog_article_client.article_not_found")); }); return () => controller.abort(); }, [slug, tKey]);
  if (error) return <section className="section"><div className="container empty-state">{error}<Link className="btn btn-teal" href="/blog">{tKey("store.blog.detail.blog_article_client.back_to_blog")}</Link></div></section>;
  if (!post) return <section className="section"><div className="container empty-state">{tKey("store.blog.detail.blog_article_client.loading")}</div></section>;
  return <article className="section blog-article-section"><script type="application/ld+json" dangerouslySetInnerHTML={{ __html: serializeJsonLd({ "@context": "https://schema.org", "@type": "Article", headline: post.title, description: post.meta_description || post.excerpt, image: post.cover_image || undefined, datePublished: post.published_at || post.created_at, dateModified: post.updated_at, publisher: { "@type": "Organization", name: "MICROSTAR INFORMATIQUE" } }) }} /><div className="container narrow-container"><div className="breadcrumbs"><Link href="/">{tKey("store.blog.detail.blog_article_client.home")}</Link> / <Link href="/blog">{tKey("store.blog.detail.blog_article_client.blog")}</Link> / {post.title}</div>{post.cover_image && <Image className="blog-article-cover" src={post.cover_image} alt={post.title} width={1200} height={640} priority unoptimized onError={onCatalogImageError} />}<span className="blog-card-kicker">MICROSTAR · {tKey("store.eyebrow.tech_guide")}</span><h1>{post.title}</h1><p className="blog-article-excerpt">{post.excerpt}</p><div className="blog-article-content">{post.content}</div><Link href="/blog" className="btn btn-outline">← {tKey("store.blog.detail.blog_article_client.all_articles")}</Link></div></article>;
}
