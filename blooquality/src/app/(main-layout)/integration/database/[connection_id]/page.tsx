import { Separator } from "@/components/ui/separator";
import { DbConnectionHeader } from "@/app/(main-layout)/integration/database/[connection_id]/ui/components/db-connection-header";
import { DbMainActions } from "@/app/(main-layout)/integration/database/[connection_id]/ui/components/db-main-actions";

export default async function DatabaseConnectionPage({
  params,
  searchParams,
}: {
  params: Promise<{ connection_id: string }>;
  searchParams: Promise<{ engine: string; db: string; expires_at: string }>;
}) {
  const { connection_id } = await params;
  const { engine, db, expires_at } = await searchParams;

  return (
    <main className="flex-1 px-16 space-y-4">
      <DbConnectionHeader
        dbInfo={{
          db,
          engine,
          expires_at,
          connection_id,
        }}
      />
      <Separator />

      <DbMainActions dbName={db} connection_id={connection_id} />
    </main>
  );
}
