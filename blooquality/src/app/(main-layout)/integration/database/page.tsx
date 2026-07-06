import { DbConnectionForm } from "@/app/(main-layout)/integration/database/ui/components/db-connection-form";
import { Separator } from "@/components/ui/separator";

export const metadata = {
  title: "Conectar base de datos",
};

export default function Page() {
  return (
    <main className="flex-1 px-16 space-y-4">
      <h1 className="text-2xl font-bold">Conectar base de datos</h1>
      <p className="text-muted-foreground">
        Ingresa las credenciales y datos de tu base de datos para establecer la
        conexión. Asegúrate de que los datos sean correctos para poder
        conectarte exitosamente.
      </p>

      <Separator />

      <DbConnectionForm />
    </main>
  );
}
