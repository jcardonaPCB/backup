import { SidebarContent } from "../ui/sidebar";
import {
  LucideBookOpenCheck,
  LucideBoxes,
  LucideBuilding,
  LucideCalendarSync,
  LucideCircleCheckBig,
  LucideClipboardType,
  LucideDatabase,
  LucideDatabaseZap,
  LucideFolderClock,
  LucideGrid2X2,
  LucideListChecks,
  LucideNotebookPen,
  LucideNotebookTabs,
  LucideScanLine,
  LucideSpellCheck,
  RectangleEllipsis,
} from "lucide-react";
import { AppSideBarMenuGroup, AppSidebarMenuItem } from "./menu-item";
import React from "react";
import { ROLES } from "@/lib/schema/roles";
import { auth } from "@/auth";

type Nav = {
  defaultOpen?: boolean;
  groupName: string;
  rolesRequired: ROLES[]; // THE USER NEEDS ANY ROLE HERE TO ACCESS
  child: {
    label: string;
    icon: React.ReactElement; // lucide icon
    href: string;
    rolesRequired?: ROLES[]; // this is for child navigation
  }[];
};
const nav: Nav[] = [
  {
    defaultOpen: true,
    groupName: "Integración",
    rolesRequired: [ROLES.ADMIN],
    child: [
      {
        label: "Conectar base de datos",
        icon: <LucideDatabase />,
        href: "/integration/database",
      },
    ],
  },
  {
    defaultOpen: true,
    groupName: "Tableros",
    rolesRequired: [ROLES.USER],
    child: [
      {
        label: "Catálogo",
        icon: <LucideDatabaseZap />,
        href: "/dashboard?type=catalog",
      },
      {
        label: "Glosario",
        icon: <LucideNotebookPen />,
        href: "/dashboard?type=glossary",
      },
      {
        label: "Perfilado",
        icon: <LucideScanLine />,
        href: "/dashboard?type=profiling",
      },
      {
        label: "Diagnóstico",
        icon: <LucideListChecks />,
        href: "/dashboard?type=diagnosis",
      },
      {
        label: "Remediación",
        icon: <LucideCircleCheckBig />,
        href: "/dashboard?type=remediation",
      },
    ],
  },
  {
    defaultOpen: true,
    rolesRequired: [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
    groupName: "Parametrización",
    child: [
      {
        label: "Filiales",
        icon: <LucideBuilding />,
        href: "/parameterization/subsidiaries",
        rolesRequired: [ROLES.ADMIN],
      },
      {
        label: "Fuentes",
        icon: <LucideDatabase />,
        href: "/parameterization/sources",
        rolesRequired: [ROLES.ADMIN],
      },
      {
        label: "Activos de información",
        icon: <LucideBoxes />,
        href: "/parameterization/information-assets",
      },
      {
        label: "Tipos de campos",
        icon: <RectangleEllipsis />,
        href: "/parameterization/field-types",
      },
      {
        label: "Campos",
        icon: <LucideGrid2X2 />,
        href: "/parameterization/source-fields",
      },
      {
        label: "Glosario",
        icon: <LucideNotebookPen />,
        href: "/parameterization/glossary",
      },
      {
        label: "Cron Jobs",
        icon: <LucideCalendarSync />,
        href: "/config/cron-jobs",
      },
    ],
  },
  {
    defaultOpen: false,
    rolesRequired: [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
    groupName: "Perfilado",
    child: [
      {
        label: "Ejecutar perfilado",
        icon: <LucideScanLine />,
        href: "/profiling/run",
      },
    ],
  },
  {
    groupName: "Reglas",
    rolesRequired: [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
    child: [
      {
        label: "Categoría de reglas",
        icon: <LucideClipboardType />,
        href: "/rules/rule-types",
      },
      { label: "Mis reglas", icon: <LucideSpellCheck />, href: "/rules" },
      {
        label: "Banco de reglas",
        icon: <LucideBookOpenCheck />,
        href: "/rules/import",
      },
    ],
  },
  {
    groupName: "Diagnóstico",
    rolesRequired: [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
    child: [
      {
        label: "Ejecutar diagnóstico",
        icon: <LucideListChecks />,
        href: "/diagnosis/run",
      },
      {
        label: "Hallazgos",
        icon: <LucideFolderClock />,
        href: "/diagnosis/findings",
      },
    ],
  },
  {
    groupName: "Remediación",
    rolesRequired: [ROLES.ADMIN, ROLES.SUBSIDIARY_USER],
    child: [
      {
        label: "Planes de mejora",
        icon: <LucideNotebookTabs />,
        href: "/remediation/plans",
      },
      {
        label: "Ejecutar remediación",
        icon: <LucideCircleCheckBig />,
        href: "/remediation/run",
      },
    ],
  },
];

export async function AppSidebarContent() {
  const session = await auth();
  const roles = session?.user?.roles ?? [];
  return (
    <SidebarContent className="pb-2">
      {nav.map(
        (g) =>
          g.rolesRequired.some((r) => roles.includes(r)) && (
            <React.Fragment key={g.groupName}>
              <AppSideBarMenuGroup
                root={g.child[0].href.split("/")[1]}
                label={g.groupName}
                defaultOpen={g.defaultOpen}
              >
                {g.child.map((c) =>
                  c.rolesRequired === undefined ? (
                    <AppSidebarMenuItem key={c.label} {...c} />
                  ) : (
                    c.rolesRequired.some((r) => roles.includes(r)) && (
                      <AppSidebarMenuItem key={c.label} {...c} />
                    )
                  ),
                )}
              </AppSideBarMenuGroup>
              <hr />
            </React.Fragment>
          ),
      )}
    </SidebarContent>
  );
}
