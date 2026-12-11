import type { Metadata } from "next";
import OrdinateurTiaretClient from "./ordinateur-tiaret-client";

const siteBase = (process.env.NEXT_PUBLIC_SITE_URL || "http://127.0.0.1:3000").replace(/\/$/, "");
export const metadata: Metadata = {
  title: "Ordinateur portable à Tiaret | MICROSTAR INFORMATIQUE",
  description: "Découvrez les ordinateurs portables chez MICROSTAR INFORMATIQUE à Tiaret. Comparez les modèles, caractéristiques et prix en dinars algériens.",
  alternates: { canonical: `${siteBase}/ordinateurs-portables-tiaret` },
  openGraph: {
    type: "website",
    url: `${siteBase}/ordinateurs-portables-tiaret`,
    title: "Ordinateur portable à Tiaret | MICROSTAR INFORMATIQUE",
    description: "Ordinateurs portables pour les études, le travail et le gaming à Tiaret.",
    images: [{ url: `${siteBase}/logo.svg`, alt: "MICROSTAR INFORMATIQUE" }],
  },
};

export default function OrdinateursPortablesTiaretPage() {
  return <OrdinateurTiaretClient />;
}
