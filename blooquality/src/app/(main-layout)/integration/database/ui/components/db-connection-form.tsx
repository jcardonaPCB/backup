"use client";

import { Button } from "@/components/ui/button";
import {
  Field,
  FieldContent,
  FieldError,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { useEffect } from "react";
import { Control, Controller, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import z from "zod";
import {
  connectToDatabase,
  connectToDatabaseResponse,
} from "@/app/(main-layout)/integration/database/actions/db-intregation.actions";
import { unwrapApiResponsePromise } from "@/lib/api";
import { ApiException } from "@/lib/schema/api-types";
import { useRouter } from "next/navigation";

const formSchema = z.object({
  host: z.string().nonempty({ message: "El host es requerido" }),
  username: z
    .string()
    .nonempty({ message: "El nombre de usuario es requerido" }),
  password: z.string().nonempty({ message: "La contraseña es requerida" }),
  database: z
    .string()
    .nonempty({ message: "El nombre de la base de datos es requerida" }),
  port: z
    .string()
    .regex(/^\d+$/, { message: "El número de puerto debe ser un número" })
    .nonempty({ message: "El puerto es requerido" }),
  engine_type: z
    .string()
    .nonempty({ message: "El tipo de base de datos es requerido" }),
});

type FormSchema = z.infer<typeof formSchema>;

const FormTextField = ({
  control,
  name,
  label,
  placeholder,
}: {
  control: Control<FormSchema>;
  name: string;
  label: string;
  placeholder: string;
}) => {
  return (
    <Controller
      name={name as keyof FormSchema}
      control={control}
      render={({ field, fieldState }) => (
        <Field data-invalid={fieldState.invalid}>
          <FieldLabel htmlFor={name}>{label}</FieldLabel>
          <Input
            {...field}
            id={name}
            aria-invalid={fieldState.invalid}
            placeholder={placeholder}
            value={field.value}
            onChange={field.onChange}
            onBlur={field.onBlur}
            type={name === "password" ? "password" : "text"}
          />
          {fieldState.invalid && <FieldError errors={[fieldState.error]} />}
        </Field>
      )}
    />
  );
};

const databaseTypes = [
  { value: "postgresql", label: "PostgreSQL", port: 5432 },
  { value: "mysql", label: "MySQL", port: 3306 },
  { value: "mariadb", label: "MariaDB", port: 3306 },
  { value: "mssql", label: "Microsoft SQL Server", port: 1433 },
  { value: "oracle", label: "Oracle", port: 1521 },
  { value: "sqlite", label: "SQLite", port: 0 },
  { value: "mongodb", label: "MongoDB", port: 27017 },
] as const;

export function DbConnectionForm() {
  const queryClient = useQueryClient();
  const router = useRouter();

  const form = useForm<FormSchema>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      host: "",
      username: "",
      password: "",
      database: "",
      port: "",
      engine_type: "postgresql",
    },
  });

  const sendDatabaseConnection = useMutation<
    connectToDatabaseResponse,
    ApiException,
    FormSchema
  >({
    mutationKey: ["database-connection"],
    mutationFn: async (data: FormSchema) =>
      await unwrapApiResponsePromise(connectToDatabase(data)),
    onSuccess: (response) => {
      console.log("🚀 ~ DbConnectionForm ~ response:", response);
      queryClient.invalidateQueries({ queryKey: ["database-connection"] });
      toast.success(`Conexión exitosa a la base de datos ${response.database}`);
      router.push(
        `/integration/database/${response.connection_id}?engine=${response.engine_type}&db=${response.database}&expires_at=${response.expires_at}`,
      );
    },
    onError: (error) => {
      console.error("error", error);
      toast.error(`Ha ocurrido un error al conectar a la base de datos.`);
    },
  });

  const engine_type = useWatch({ control: form.control, name: "engine_type" });

  useEffect(() => {
    if (engine_type) {
      const port = databaseTypes.find((t) => t.value === engine_type)?.port;
      if (port) {
        form.setValue("port", port.toString());
      }
    }
  }, [engine_type]);

  const onSubmit = (data: FormSchema) => {
    sendDatabaseConnection.mutateAsync(data);
  };

  return (
    <form
      onSubmit={form.handleSubmit(onSubmit)}
      className="w-full max-w-2xl border border-zinc-300 dark:border-zinc-700 rounded-lg p-8 space-y-8"
    >
      <FieldGroup className="grid md:grid-cols-2 grid-cols-1 gap-6">
        <FormTextField
          control={form.control}
          name="host"
          label="Host"
          placeholder="localhost o dirección IP"
        />
        <FormTextField
          control={form.control}
          name="port"
          label="Puerto"
          placeholder="5432"
        />
        <FormTextField
          control={form.control}
          name="database"
          label="Nombre de la base de datos"
          placeholder="mi_base_de_datos"
        />
        <FormTextField
          control={form.control}
          name="username"
          label="Nombre de usuario"
          placeholder="admin"
        />
        <FormTextField
          control={form.control}
          name="password"
          label="Contraseña"
          placeholder="Contraseña"
        />

        <Controller
          name="engine_type"
          control={form.control}
          render={({ field, fieldState }) => (
            <Field orientation="vertical" data-invalid={fieldState.invalid}>
              <FieldContent>
                <FieldLabel htmlFor="form-rhf-select-engine_type">
                  Base de datos
                </FieldLabel>

                {fieldState.invalid && (
                  <FieldError errors={[fieldState.error]} />
                )}
              </FieldContent>
              <Select
                name={field.name}
                value={field.value}
                onValueChange={field.onChange}
              >
                <SelectTrigger
                  id="form-rhf-select-engine_type"
                  aria-invalid={fieldState.invalid}
                >
                  <SelectValue placeholder="Selecciona un tipo de base de datos" />
                </SelectTrigger>
                <SelectContent position="item-aligned">
                  {databaseTypes.map((engine_type, index) => (
                    <SelectItem key={index} value={engine_type.value}>
                      {engine_type.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Field>
          )}
        />
      </FieldGroup>

      <Separator />

      <div className="flex gap-4">
        <Button
          type="submit"
          size="lg"
          className="rounded-md min-w-[120px]"
          disabled={sendDatabaseConnection.isPending}
        >
          {sendDatabaseConnection.isPending ? (
            <Loader2 className="size-4 animate-spin" />
          ) : (
            "Conectar"
          )}
        </Button>
        <Button
          type="button"
          variant="outline"
          size="lg"
          className="rounded-md"
          onClick={() => form.reset()}
        >
          Limpiar
        </Button>
      </div>
    </form>
  );
}
