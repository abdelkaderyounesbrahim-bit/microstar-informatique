"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useLocale } from "@/providers/locale-provider";
import { Icon } from "@/components/ui/icon";
import { LanguagePicker } from "@/components/layout/language-picker";

const links = [
  { href: "/admin", icon: "home" as const, ar: "لوحة التحكم", fr: "Tableau de bord", en: "Dashboard" },
  { href: "/admin/orders", icon: "receipt" as const, ar: "الطلبات", fr: "Commandes", en: "Orders" },
  { href: "/admin/products", icon: "box" as const, ar: "المنتجات", fr: "Produits", en: "Products" },
  { href: "/admin/categories", icon: "grid" as const, ar: "التصنيفات", fr: "Catégories", en: "Categories" },
  { href: "/admin/brands", icon: "tag" as const, ar: "الماركات", fr: "Marques", en: "Brands" },
  { href: "/admin/offers", icon: "percent" as const, ar: "العروض", fr: "Promotions", en: "Promotions" },
  { href: "/admin/campaigns", icon: "megaphone" as const, ar: "الحملات والباقات", fr: "Campagnes & packs", en: "Campaigns & bundles", translationKey: "admin.navigation.campaigns_bundles" },
  { href: "/admin/blog", icon: "bookOpen" as const, ar: "المدونة", fr: "Blog", en: "Blog" },
  { href: "/admin/homepage", icon: "grid" as const, ar: "التحكم في الصفحة الرئيسية", fr: "Page d'accueil", en: "Homepage controls" },
  { href: "/admin/settings", icon: "lock" as const, ar: "الإعدادات والأمان", fr: "Paramètres et sécurité", en: "Settings & security", translationKey: "admin.navigation.settings_security" },
];

export function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { t, tKey } = useLocale();
  const [collapsed, setCollapsed] = useState(false);
  const [username, setUsername] = useState("owner");
  const [ready, setReady] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    try { setCollapsed(localStorage.getItem("microstar-admin-sidebar") === "collapsed"); }
    catch { setCollapsed(false); }
  }, []);

  // Close the phone drawer after a route change, without remounting the shell.
  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  // Validate the admin session once. Re-check only after returning from login/logout.
  // Previously this ran on every navigation and replaced the entire shell with a
  // loading screen, which looked like a page shake when opening Brands or Products.
  useEffect(() => {
    if (pathname === "/admin/login" || ready) return;

    let active = true;
    api<{ authenticated: boolean; username: string | null }>("/admin/session")
      .then((data) => {
        if (!active) return;
        if (!data.authenticated) {
          router.replace("/admin/login");
          return;
        }
        setUsername(data.username || "owner");
        setReady(true);
      })
      .catch(() => {
        if (active) router.replace("/admin/login");
      });

    return () => { active = false; };
  }, [pathname, ready, router]);

  useEffect(() => {
    if (!mobileOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [mobileOpen]);

  if (pathname === "/admin/login") return <>{children}</>;
  if (!ready) return <div className="admin-loading">MICROSTAR · {tKey("admin.components.admin_shell.checking_session")}</div>;

  const toggle = () => {
    setCollapsed((value) => {
      const next = !value;
      try { localStorage.setItem("microstar-admin-sidebar", next ? "collapsed" : "expanded"); }
      catch { /* Sidebar preference is optional. */ }
      return next;
    });
  };

  const handleSidebarToggle = () => {
    if (window.matchMedia("(max-width: 760px)").matches) {
      setMobileOpen((value) => !value);
      return;
    }
    toggle();
  };

  const logout = async () => {
    try { await api("/admin/logout", { method: "POST" }); }
    finally {
      setReady(false);
      router.replace("/admin/login");
    }
  };

  const pageTitle = links.find((link) =>
    link.href === "/admin"
      ? pathname === "/admin"
      : pathname === link.href || pathname.startsWith(`${link.href}/`)
  );
  const closeMobileMenu = () => setMobileOpen(false);

  return (
    <div className={`admin-shell-v2 ${collapsed ? "is-collapsed" : ""} ${mobileOpen ? "mobile-open" : ""}`}>
      <aside className="admin-sidebar-v2">
        <div className="admin-brandbar">
          <Link href="/admin" className="admin-brand-logo" onClick={closeMobileMenu}>
            <Image src="/logo.svg" alt="MICROSTAR" width={210} height={60} priority />
          </Link>
          <button
            type="button"
            className="admin-sidebar-toggle"
            onClick={handleSidebarToggle}
            aria-label={mobileOpen ? tKey("admin.components.admin_shell.close_menu") : (collapsed ? tKey("admin.components.admin_shell.show_menu") : tKey("admin.components.admin_shell.collapse_menu"))}
            aria-expanded={mobileOpen || !collapsed}
            aria-controls="admin-navigation"
            title={mobileOpen ? tKey("admin.components.admin_shell.close_menu") : (collapsed ? tKey("admin.components.admin_shell.show_menu") : tKey("admin.components.admin_shell.collapse_menu"))}
          >
            <Icon name={mobileOpen ? "close" : collapsed ? "chevronLeft" : "menu"} className={collapsed ? "admin-toggle-icon-collapsed" : ""} />
          </button>
        </div>

        <div className="admin-profile">
          <span className="admin-profile-avatar">{username.slice(0, 1).toUpperCase()}</span>
          <div><strong>{username}</strong><small>{tKey("admin.profile.administrator")}</small></div>
        </div>

        <nav id="admin-navigation" className="admin-v2-nav" aria-label={tKey("admin.components.admin_shell.admin_navigation")}>
          {links.map((link) => {
            const active = pathname === link.href || (link.href !== "/admin" && pathname.startsWith(`${link.href}/`));
            const label = "translationKey" in link && link.translationKey
              ? tKey(link.translationKey)
              : t(link.ar, link.fr, link.en);
            return (
              <Link key={link.href} href={link.href} className={active ? "active" : ""} title={label} onClick={closeMobileMenu}>
                <Icon name={link.icon} />
                <span>{label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="admin-v2-bottom">
          <button type="button" onClick={logout}><Icon name="logout" /><span>{tKey("admin.components.admin_shell.log_out")}</span></button>
        </div>
      </aside>

      {mobileOpen && <button className="admin-mobile-scrim" type="button" aria-label={tKey("admin.components.admin_shell.close_menu")} onClick={closeMobileMenu} />}

      <main className="admin-main-v2">
        <header className="admin-topbar-v2">
          <div className="admin-topbar-title">
            <button
              className="admin-mobile-toggle"
              type="button"
              onClick={() => setMobileOpen((value) => !value)}
              aria-expanded={mobileOpen}
              aria-controls="admin-navigation"
              aria-label={tKey("admin.components.admin_shell.open_admin_menu")}
            >
              <Icon name={mobileOpen ? "close" : "menu"} />
            </button>
            <div>
              <span className="admin-eyebrow">MICROSTAR / {tKey("admin.eyebrow.back_office")}</span>
              <h1>{pageTitle ? t(pageTitle.ar, pageTitle.fr, pageTitle.en) : tKey("admin.components.admin_shell.administration")}</h1>
            </div>
          </div>
          <div className="admin-top-actions">
<LanguagePicker />
            <Link href="/" className="admin-open-store"><Icon name="home" /><span>{tKey("admin.components.admin_shell.store")}</span></Link>
          </div>
        </header>
        <div className="admin-v2-content">{children}</div>
        <footer className="admin-v2-footer">MICROSTAR INFORMATIQUE · TIARET</footer>
      </main>
    </div>
  );
}
