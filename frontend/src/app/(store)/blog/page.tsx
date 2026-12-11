import type { Metadata } from "next";
import BlogIndexClient from "./blog-index-client";

export const metadata: Metadata = {
  title: "Blog informatique MICROSTAR à Tiaret",
  description: "Conseils d'achat, guides informatiques et explications pratiques sur les ordinateurs, imprimantes et accessoires.",
  alternates: { canonical: "/blog" },
  openGraph: { title: "Blog MICROSTAR", description: "Guides et conseils informatiques à Tiaret.", type: "website" },
};

export default function BlogIndexPage() { return <BlogIndexClient />; }
