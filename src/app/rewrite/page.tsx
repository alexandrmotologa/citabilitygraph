import { RewriteStudio } from "@/components/RewriteStudio";

export default async function RewritePage({
  searchParams,
}: {
  searchParams: Promise<{ id?: string }>;
}) {
  const params = await searchParams;
  return <RewriteStudio initialAuditId={params.id} />;
}
