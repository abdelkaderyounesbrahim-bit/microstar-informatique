import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "teal" | "outline" | "danger";
export function Button({ variant = "primary", size = "md", className = "", ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: "sm" | "md"; }) {
  return <button className={`btn btn-${variant} ${size === "sm" ? "btn-small" : ""} ${className}`} {...props} />;
}
