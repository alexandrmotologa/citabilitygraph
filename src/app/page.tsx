import { AuditWorkspace } from "@/components/AuditWorkspace";

export default async function HomePage({
  searchParams,
}: {
  searchParams: Promise<{ id?: string }>;
}) {
  const params = await searchParams;
  return <AuditWorkspace initialAuditId={params.id} />;
}
