"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useLocale } from "@/providers/locale-provider";

export function AdminPageTitle({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode ;}) { return <div className="admin-page-title"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div> ;}
export function AdminPanel({ title, children, action }: { title?: string; children: ReactNode; action?: ReactNode ;}) { return <section className="admin-panel-v2">{(title || action) && <div className="admin-panel-v2-head">{title && <h3>{title}</h3>}{action}</div>}{children}</section> ;}
export function AdminSearch({ value, onChange, placeholder }: { value: string; onChange: (value: string) => void; placeholder?: string ;}) { return <input className="field admin-search-v2" value={value} onChange={e => onChange(e.target.value)} placeholder={placeholder || "Rechercher..."} /> ;}
export function LoadingState() { const { tKey } = useLocale(); return <div className="admin-empty">{tKey("admin.components.admin_primitives.loading")}</div> ;}
export function ErrorState({ message }: { message: string ;}) { return <div className="notice notice-error">{message}</div> ;}
export function EmptyState({ message }: { message: string ;}) { return <div className="admin-empty">{message}</div> ;}
export function ActionButton({ children, onClick, danger = false }: { children: ReactNode; onClick: () => void; danger?: boolean ;}) { return <button type="button" className={`btn btn-small ${danger ? "btn-danger" : "btn-outline"}`} onClick={onClick}>{children}</button> ;}
export function Table({ children }: { children: ReactNode ;}) { return <div className="admin-table-scroll"><table className="admin-table-v2">{children}</table></div> ;}
export function BackLink({ href = "/admin" }: { href?: string ;}) { const { tKey } = useLocale(); return <Link className="text-link" href={href}>{tKey("admin.components.admin_primitives.back")}</Link> ;}
