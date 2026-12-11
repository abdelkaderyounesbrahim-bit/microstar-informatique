import { ProductForm } from "@/components/admin/product-form";
import { AdminPageTitle } from "@/components/admin/admin-primitives";
export default async function EditProductPage({ params }: { params: Promise<{ id: string ;}> ;}) { const { id } = await params; return <><AdminPageTitle title="تعديل المنتج / Modifier le produit" /><ProductForm productId={Number(id)} /></> ;}
