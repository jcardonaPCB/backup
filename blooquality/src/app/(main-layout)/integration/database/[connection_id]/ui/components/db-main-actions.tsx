"use client";

import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { Camera, Database, Network } from "lucide-react";
import { useRouter } from "next/navigation";

type DbMainActionsProps = {
  dbName: string;
  connection_id: string;
};

export function DbMainActions({ dbName, connection_id }: DbMainActionsProps) {
  const router = useRouter();

  const cardsActions = [
    {
      title: "Explorar",
      description:
        "Navega schemas, revisa tablas y previsualiza datos antes de importar.",
      icon: Network,
      href: `/integration/database/${connection_id}/explore`,
      bgColor: "bg-blue-400/20",
      textColor: "text-blue-500",
    },
    {
      title: "Metadatos",
      description:
        "Audita el schema, guarda versiones y detecta cambios en columnas.",
      icon: Camera,
      href: `/integration/database/${connection_id}/metadata`,
      bgColor: "bg-yellow-500/20",
      textColor: "text-yellow-700",
    },
    {
      title: "Importar tablas",
      description:
        "Trae datos a tenant_data. El proceso corre en segundo plano.",
      icon: Database,
      href: `/integration/database/${connection_id}/import-tables`,
      bgColor: "bg-orange-400/20",
      textColor: "text-orange-500",
    },
  ];

  return (
    <section className="space-y-6">
      <div className="flex flex-col gap-2">
        <h2 className="text-2xl font-bold">Acciones disponibles</h2>
        <p className="text-muted-foreground">
          Conectado a <span className="underline font-medium">{dbName}</span>.
          Elige una acción para continuar.
        </p>
      </div>

      <div className="flex flex-wrap gap-4">
        {cardsActions.map(
          ({ title, description, icon: Icon, href, bgColor, textColor }) => (
            <Card
              key={title}
              className="w-full md:max-w-3xs hover:shadow-md transition-all duration-300 cursor-pointer hover:scale-105"
              onClick={() => router.push(href)}
            >
              <CardHeader>
                <div
                  className={cn(
                    `size-10 ${bgColor} rounded-lg flex items-center justify-center mb-2`,
                  )}
                >
                  <Icon className={cn(`size-6 ${textColor}`)} />
                </div>
                <CardTitle>{title}</CardTitle>
                <CardDescription>{description}</CardDescription>
              </CardHeader>
            </Card>
          ),
        )}
      </div>
    </section>
  );
}
