"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import type { BlogPost } from "@/types";
import { useLocale } from "@/providers/locale-provider";
import { AdminPageTitle, AdminPanel, ActionButton, EmptyState, ErrorState } from "@/components/admin/admin-primitives";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";

const empty = { title: "", slug: "", excerpt: "", content: "", cover_image: "", is_published: false };
const BLOG_STARTERS = [
  { label: "Choisir un laptop pour les études", title: "Comment choisir un ordinateur portable pour les études ?", slug: "choisir-laptop-etudes", excerpt: "Les critères essentiels pour choisir un ordinateur portable adapté aux cours, recherches et travaux universitaires.", content: "Choisir un ordinateur portable pour les études dépend d'abord de votre filière et de vos usages.\n\nProcesseur : privilégiez un processeur récent adapté à vos logiciels. Pour la bureautique, les recherches et les cours en ligne, un modèle d'entrée ou de milieu de gamme peut suffire.\n\nMémoire vive : 8 Go constituent un point de départ confortable pour un usage courant. 16 Go apportent davantage de marge pour le multitâche et les logiciels plus lourds.\n\nStockage : un SSD rend le démarrage et l'ouverture des applications beaucoup plus rapides. Vérifiez aussi la capacité dont vous avez besoin pour vos documents.\n\nÉcran, poids et autonomie : choisissez une taille agréable à transporter et à utiliser pendant les cours.\n\nChez MICROSTAR INFORMATIQUE à Tiaret, comparez les modèles selon votre budget et demandez conseil avant de choisir." },
  { label: "SSD ou HDD ?", title: "SSD ou HDD : quelles différences et lequel choisir ?", slug: "difference-ssd-hdd", excerpt: "Comprenez les différences entre SSD et disque dur HDD pour choisir le stockage adapté à votre ordinateur.", content: "Le SSD et le HDD servent à stocker le système, les logiciels et les fichiers, mais leur fonctionnement est différent.\n\nUn SSD utilise une mémoire flash. Il est généralement beaucoup plus rapide au démarrage et lors de l'ouverture des programmes. Il ne comporte pas de pièces mécaniques en mouvement.\n\nUn HDD utilise des plateaux magnétiques. Il offre souvent une grande capacité à un coût intéressant, ce qui peut convenir à l'archivage de nombreux fichiers.\n\nPour un ordinateur principal, un SSD est généralement le meilleur choix pour la réactivité. Un HDD peut compléter le stockage lorsque vous avez besoin de beaucoup d'espace.\n\nLe bon choix dépend de votre budget, de la capacité recherchée et de votre usage." },
  { label: "PC pour le gaming", title: "Quel ordinateur choisir pour jouer aux jeux vidéo ?", slug: "choisir-pc-gaming", excerpt: "Les composants importants pour choisir un PC gaming équilibré selon les jeux et le budget.", content: "Pour choisir un PC gaming, il faut regarder l'ensemble des composants et pas seulement le processeur.\n\nCarte graphique : elle joue un rôle majeur dans les performances en jeu. Choisissez-la selon la résolution et les jeux auxquels vous souhaitez jouer.\n\nProcesseur : il doit être équilibré avec la carte graphique pour éviter de limiter les performances.\n\nRAM : 16 Go constituent une base courante pour de nombreux jeux modernes ; certains usages peuvent bénéficier de davantage.\n\nSSD : il réduit les temps de chargement et améliore le confort d'utilisation.\n\nÉcran : vérifiez la résolution et le taux de rafraîchissement pris en charge par votre configuration.\n\nDéfinissez votre budget et vos jeux préférés avant de choisir les composants." },
  { label: "Bien choisir sa RAM", title: "Comment choisir la mémoire RAM de son ordinateur ?", slug: "choisir-ram-ordinateur", excerpt: "Capacité, génération et compatibilité : les points à vérifier avant d'ajouter de la mémoire vive.", content: "La RAM est la mémoire utilisée par l'ordinateur pendant que les applications fonctionnent. Une quantité suffisante facilite le multitâche.\n\nCapacité : adaptez la quantité à votre usage. La navigation, la bureautique et les cours n'ont pas les mêmes besoins que la création ou les logiciels professionnels.\n\nCompatibilité : vérifiez la génération DDR, le format DIMM ou SO-DIMM, la capacité maximale prise en charge et les caractéristiques indiquées par le fabricant.\n\nConfiguration : certains ordinateurs profitent d'une installation en double canal avec des modules adaptés.\n\nAvant l'achat, identifiez le modèle exact de votre PC ou de votre carte mère pour éviter une mémoire incompatible." },
  { label: "PC pour le bureau", title: "Quelles caractéristiques pour un PC de bureautique ?", slug: "pc-bureautique-caracteristiques", excerpt: "Les composants à privilégier pour un ordinateur destiné à la bureautique, aux études et au travail quotidien.", content: "Un PC de bureautique doit être réactif, fiable et adapté aux logiciels utilisés chaque jour.\n\nProcesseur : un modèle moderne d'entrée ou de milieu de gamme convient à la navigation, aux documents et aux visioconférences.\n\nRAM : 8 Go peuvent suffire pour un usage simple. 16 Go sont plus confortables si vous ouvrez plusieurs applications en même temps.\n\nStockage : privilégiez un SSD pour un démarrage rapide et une utilisation fluide.\n\nÉcran et accessoires : choisissez un écran confortable, un clavier et une souris adaptés à votre espace de travail.\n\nÉtablissez une liste de vos logiciels et de vos habitudes pour ne pas payer pour des performances dont vous n'avez pas besoin." },
];
function makeSlug(value: string) {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 220);
}

export default function AdminBlogPage() {
  const { t, tKey } = useLocale();
  const [items, setItems] = useState<BlogPost[]>([]);
  const [form, setForm] = useState({ ...empty, id: 0 });
  const [busy, setBusy] = useState(false);
  const [uploadingCover, setUploadingCover] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    api<{ items: BlogPost[] }>("/admin/blog", { signal: controller.signal }).then((result) => setItems(result.items)).catch((cause: unknown) => {
      if (!(cause instanceof DOMException && cause.name === "AbortError")) setError(tKey("store.blog.blog_index_client.could_not_load_articles"));
    });
    return () => controller.abort();
  }, [reload, t, tKey]);

  const setField = (key: keyof typeof empty, value: string | boolean) => setForm((current) => ({ ...current, [key]: value }));
  const reset = () => { setForm({ ...empty, id: 0 }); setError(""); setNotice(""); };

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (busy) return;
    const title = form.title.trim();
    const slug = form.slug.trim() || makeSlug(title) || `microstar-article-${Date.now()}`;
    if (title.length < 3 || form.content.trim().length < 30) { setError(tKey("admin.blog.title_must_be_at_least")); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const payload = { ...form, title, slug, content: form.content.trim() };
      await api(form.id ? `/admin/blog/${form.id}` : "/admin/blog", { method: form.id ? "PUT" : "POST", body: JSON.stringify(payload) });
      setNotice(tKey("admin.blog.article_saved")); reset(); setReload((v) => v + 1);
    } catch (cause: unknown) {
      const detail = cause instanceof Error ? cause.message : "";
      setError(detail.includes("article_slug_exists") ? tKey("admin.blog.this_slug_is_already_used") : tKey("admin.blog.could_not_save_the_article"));
    } finally { setBusy(false); }
  }

  function edit(post: BlogPost) {
    setForm({ id: post.id, title: post.title, slug: post.slug, excerpt: post.excerpt, content: post.content, cover_image: post.cover_image, is_published: post.is_published });
    setError(""); setNotice(""); window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function uploadCover(file: File | undefined) {
    if (!file || uploadingCover) return;
    const body = new FormData();
    body.set("file", file);
    setUploadingCover(true); setError("");
    try {
      const result = await api<{ image_path: string }>("/admin/blog/upload-cover", { method: "POST", body });
      setField("cover_image", result.image_path);
      setNotice(tKey("admin.blog.cover_image_uploaded"));
    } catch (cause: unknown) {
      const message = cause instanceof Error ? cause.message : "";
      setError(t(`تعذر رفع صورة الغلاف${message ? `: ${message}` : "."}`, `Impossible de téléverser l'image${message ? ` : ${message}` : "."}`, `Could not upload the cover image${message ? `: ${message}` : "."}`));
    } finally { setUploadingCover(false); }
  }

  async function remove(post: BlogPost) {
    if (!window.confirm(t(`حذف المقال «${post.title}»؟`, `Supprimer l'article « ${post.title} » ?`, `Delete article “${post.title}”?`))) return;
    try { await api(`/admin/blog/${post.id}`, { method: "DELETE" }); setReload((v) => v + 1); if (form.id === post.id) reset(); }
    catch { setError(tKey("admin.blog.could_not_delete_the_article")); }
  }

  return <>
    <AdminPageTitle title={tKey("admin.blog.tech_blog")} subtitle={tKey("admin.blog.publish_technical_articles_with_a")} />
    {notice && <div className="notice category-notice">{notice}</div>}{error && <ErrorState message={error} />}
    <AdminPanel title={tKey("admin.blog.article_ideas")}>
      <p className="muted">{tKey("admin.blog.choose_a_topic_to_prefill")}</p>
      <div className="blog-starter-grid">{BLOG_STARTERS.map((starter) => <button className="blog-starter-chip" type="button" key={starter.slug} onClick={() => { setForm({ ...empty, ...starter, id: 0 }); setError(""); setNotice(""); window.scrollTo({ top: 0, behavior: "smooth" }); }}>{starter.label}</button>)}</div>
    </AdminPanel>
    <div className="admin-two-column blog-admin-layout">
      <AdminPanel title={form.id ? tKey("admin.blog.edit_article") : tKey("admin.blog.new_article")}>
        <form className="stack-form" onSubmit={save}>
          <label>{tKey("admin.blog.article_title")}<input className="field" required maxLength={220} value={form.title} onChange={(e) => setField("title", e.target.value)} /></label>
          <label>{tKey("admin.blog.excerpt")}<textarea className="field" rows={3} maxLength={500} value={form.excerpt} onChange={(e) => setField("excerpt", e.target.value)} /></label>
          <label>{tKey("admin.blog.article_content")}<textarea className="field blog-content-editor" rows={13} minLength={30} maxLength={30000} required value={form.content} onChange={(e) => setField("content", e.target.value)} placeholder={tKey("admin.blog.write_the_article_here_separate")} /></label>
          <div className="category-image-uploader blog-cover-uploader">
            <span className="label">{tKey("admin.blog.article_cover_image")}</span>
            <input
              id="blog-cover-file"
              className="category-image-file-input"
              type="file"
              accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
              disabled={uploadingCover}
              onChange={(event) => { void uploadCover(event.target.files?.[0]); event.currentTarget.value = ""; }}
            />
            {form.cover_image ? (
              <div className="category-image-preview blog-cover-preview">
                <img src={form.cover_image} alt={tKey("admin.blog.cover_preview")} />
                <button type="button" className="category-image-remove" onClick={() => setField("cover_image", "")} aria-label={tKey("admin.blog.remove_image")}><Icon name="trash" size={15} /></button>
              </div>
            ) : (
              <button type="button" className="category-image-drop blog-cover-pick" onClick={() => document.getElementById("blog-cover-file")?.click()} disabled={uploadingCover}>
                <Icon name="image" size={25} />
                <strong>{uploadingCover ? tKey("admin.blog.uploading") : tKey("admin.blog.no_image_selected")}</strong>
                <small>{tKey("admin.blog.click_here_to_choose_a")} · JPG · PNG · WebP — Max 5 MB</small>
              </button>
            )}
            {form.cover_image && (
              <label className="category-image-change">
                {tKey("admin.blog.change_image")}
                <input type="file" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp" disabled={uploadingCover} onChange={(event) => { void uploadCover(event.target.files?.[0]); event.currentTarget.value = ""; }} />
              </label>
            )}
            <small className="admin-hint">{tKey("admin.blog.the_image_will_be_optimized")}</small>
          </div>
          <label className="campaign-active-check"><input type="checkbox" checked={form.is_published} onChange={(e) => setField("is_published", e.target.checked)} /><span>{tKey("admin.blog.publish_this_article")}</span></label>
          <div className="flex flex-wrap gap-2"><Button variant="teal" disabled={busy}>{busy ? tKey("admin.blog.saving") : form.id ? tKey("admin.blog.save_changes") : tKey("admin.blog.save_article")}</Button>{form.id > 0 && <button type="button" className="btn btn-outline" onClick={reset}>{tKey("admin.blog.cancel")}</button>}</div>
        </form>
      </AdminPanel>
      <AdminPanel title={tKey("admin.blog.articles")}>
        <div className="admin-list-v2">{items.map((post) => <article className="admin-list-row blog-admin-row" key={post.id}>{post.cover_image && <img className="blog-admin-thumbnail" src={post.cover_image} alt="" loading="lazy" />}<div className="campaign-admin-copy"><strong>{post.title}</strong><span className={`status-badge ${post.is_published ? "confirmed" : "cancelled"}`}>{post.is_published ? tKey("admin.blog.published") : tKey("admin.blog.draft")}</span><small><Link href={`/blog/${post.slug}`} target="_blank">{tKey("admin.blog.preview")}</Link></small></div><div className="table-actions"><ActionButton onClick={() => edit(post)}>{tKey("admin.blog.edit")}</ActionButton><ActionButton danger onClick={() => remove(post)}>{tKey("admin.blog.delete")}</ActionButton></div></article>)}{!items.length && <EmptyState message={tKey("admin.blog.no_articles_yet")} />}</div>
      </AdminPanel>
    </div>
  </>;
}
