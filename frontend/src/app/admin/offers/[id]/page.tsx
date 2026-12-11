import { OfferForm } from "@/components/admin/offer-form";
import { AdminPageTitle } from "@/components/admin/admin-primitives";
export default async function EditOfferPage({ params }: { params: Promise<{ id: string ;}> ;}) { const { id } = await params; return <><AdminPageTitle title="تعديل العرض / Modifier la promotion" /><OfferForm offerId={Number(id)} /></> ;}
