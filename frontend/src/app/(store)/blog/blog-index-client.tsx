"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { onCatalogImageError } from "@/lib/image-fallback";
import { useLocale } from "@/providers/locale-provider";
import type { BlogPost } from "@/types";
import { Icon } from "@/components/ui/icon";

export default function BlogIndexPage() {
  const { tKey } = useLocale();
  const [items, setItems] = useState<BlogPost[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => { const controller = new AbortController(); api<{ items: BlogPost[] }>("/public/blog", { signal: controller.signal }).then(data => setItems(data.items)).catch(() => { if (!controller.signal.aborted) setError(tKey("store.blog.blog_index_client.could_not_load_articles")); }).finally(() => { if (!controller.signal.aborted) setLoading(false); }); return () => controller.abort(); }, [tKey]);
  return <>
    <section className="blog-hero">
      <div className="container blog-hero-inner">
        <div className="blog-hero-copy">
          <span className="blog-hero-badge"><Icon name="bookOpen" size={14} />{tKey("store.blog.blog_index_client.journal_badge")}</span>
          <span className="blog-hero-overline">MICROSTAR · {tKey("store.eyebrow.tech_guide")}</span>
          <h1>{tKey("store.blog.blog_index_client.microstar_tech_journal")}</h1>
          <p>{tKey("store.blog.blog_index_client.practical_advice_on_computers_components")}</p>
          <div className="blog-hero-footer"><span><Icon name="zap" size={15} />{tKey("store.blog.blog_index_client.explore_guides")}</span><i /></div>
        </div>
        <div className="blog-hero-art" aria-hidden="true">
          <div className="blog-hero-orbit blog-hero-orbit-one" />
          <div className="blog-hero-orbit blog-hero-orbit-two" />
          <div className="blog-hero-book"><Icon name="bookOpen" size={58} /></div>
          <span className="blog-hero-art-dot blog-hero-art-dot-one" />
          <span className="blog-hero-art-dot blog-hero-art-dot-two" />
        </div>
      </div>
    </section>
    <section className="section blog-index-section">
      <div className="container">
        <div className="blog-index-heading"><div><span className="eyebrow">{tKey("store.blog.blog_index_client.tech_guide")}</span><h2>{tKey("store.blog.blog_index_client.microstar_tech_journal")}</h2></div><span className="blog-article-count">{items.length} {tKey("store.blog.blog_index_client.articles")}</span></div>
        <div className="blog-grid">{items.map(post => <article className="blog-card" key={post.id}>{post.cover_image && <Image src={post.cover_image} alt={post.title} width={640} height={360} loading="lazy" unoptimized onError={onCatalogImageError} /> }<div><span className="blog-card-kicker">{tKey("store.blog.blog_index_client.tech_guide")}</span><h2>{post.title}</h2><p>{post.excerpt}</p><Link href={`/blog/${post.slug}`} className="text-link">{tKey("store.blog.blog_index_client.read_article")} →</Link></div></article>)}</div>
        {loading && <div className="empty-state">{tKey("store.blog.blog_index_client.loading")}</div>}{error && <div className="notice notice-error">{error}</div>}{!loading && !error && !items.length && <div className="empty-state">{tKey("store.blog.blog_index_client.no_articles_published_yet")}</div>}
      </div>
    </section>
  </>;
}
