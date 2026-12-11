export function Notice({ kind = "error", children }: { kind?: "error" | "success"; children: React.ReactNode; }) {
  return <div role="status" className={`alert alert-${kind}`}>{children}</div>;
}
