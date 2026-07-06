"use client";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Input } from "@/components/ui/input";
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { Button } from "@/components/ui/button";
import type { AddDataProps } from "@/components/shared/crud-table/crud-table";
import type { ApiException } from "@/lib/schema/api-types";
import {
  ComboboxSearch,
  ComboboxSearchOne,
} from "@/components/ui/combobox-search";
import {
  makeRuleSchema,
  type CreateRuleRequest,
  type RuleRelations,
} from "@/lib/schema/rules/rule";
import {
  RuleDimensionLabels,
  // RuleModelLabels,
  RuleStatusLabels,
  RuleTypeLabels,
} from "@/constants/enums";
import type { RuleType } from "@/lib/schema/rules/rule-type";
import { Textarea } from "@/components/ui/textarea";
import CodeMirror from "@uiw/react-codemirror";
import { PostgreSQL, sql } from "@codemirror/lang-sql";
import { autocompletion } from "@codemirror/autocomplete";
import { gruvboxDark } from "@uiw/codemirror-theme-gruvbox-dark";
import { Dropdown } from "@/components/shared/internal-forms/dropdown";
import type { SourceFieldRelations } from "@/lib/schema/parametization/source-field";
import { createRule, editRule, getRules } from "../actions/rule-actions";
import { getRuleType } from "../../rule-types/actions/rule-type-actions";
import { getSourceFields } from "@/app/(main-layout)/parameterization/source-fields/actions/source-fields-actions";
import { useState } from "react";
import { Label } from "@/components/ui/label";
import { getSources } from "@/app/(main-layout)/parameterization/sources/actions/source-actions";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import type { Source, SourceRelations } from "@/lib/schema/parametization/source";
import { unwrapApiResponsePromise } from "@/lib/api";
import { Checkbox } from "@/components/ui/checkbox";

export function AddRule({
  className,
  onDataSuccess,
  data,
}: React.ComponentProps<"div"> & AddDataProps<RuleRelations>) {
  const [disableLinter, setDisableLinter] = useState(false);
  const queryClient = useQueryClient();
  const [source, setSource] = useState<Source | SourceRelations | undefined>(
    data && data.applicationType === "SOURCE" ? data.source : undefined,
  );
  const createMessageQuery = useMutation<
    RuleRelations,
    ApiException,
    CreateRuleRequest
  >({
    mutationKey: ["create", "rule"],
    mutationFn: async (formData: CreateRuleRequest) => {
      if (data) {
        return unwrapApiResponsePromise(editRule(data.id, formData));
      } else {
        return unwrapApiResponsePromise(createRule(formData));
      }
    },
    onSuccess: (res: RuleRelations) => {
      queryClient.invalidateQueries({ queryKey: ["rules"], exact: false });
      toast.success(`Se ha creado correctamente`);
      onDataSuccess(res);
    },
    onError: async (e) => {
      switch (e.code) {
        case "RULE_NAME_EXISTS": {
          toast.warning(`Ya existe una regla con ese nombre`);
          break;
        }
        case "RULE_EXPRESSION_EXISTS": {
          toast.warning(`Ya existe una regla con la misma expressión`);
          break;
        }
        default: {
          toast.error(`Ha ocurrido un error, inténtalo más tarde`);
        }
      }
    },
  });
  let values: CreateRuleRequest | undefined;
  if (data) {
    if (data.applicationType === "FIELD") {
      values = {
        ...data,
        ruletypeId: data.ruleType?.id,
        description: data.description ?? "",
        sourceFieldIds: data.sourceFields.map((s) => s.id),
      };
    } else if (data.applicationType === "PYTHON_FUN") {
      values = {
        ...data,
        ruletypeId: data.ruleType?.id,
        description: data.description ?? "",
        sourceFieldIds: data.sourceFields.map((s) => s.id),
      };
    } else if (data.applicationType === "AI_FUN") {
      values = {
        ...data,
        ruletypeId: data.ruleType?.id,
        description: data.description ?? "",
        sourceFieldIds: data.sourceFields.map((s) => s.id),
        model: data.model ?? 'gemini-2.5-pro',
        contextFieldIds: data.contextFields?.map((s) => s.id) ?? [],
        diagnosisRuleId: data.diagnosisRules && data.diagnosisRules.length > 0 ? data.diagnosisRules[0].id : null,
      };
    } else if (data.applicationType === "AI_ENRICHMENT") {
      values = {
        ...data,
        ruletypeId: data.ruleType?.id,
        description: data.description ?? "",
        sourceFieldIds: data.sourceFields.map((s) => s.id),
        model: data.model ?? 'gemini-2.5-pro',
        targetColumn: data.targetColumn ?? "",
      }; 
    }else {
      values = {
        ...data,
        ruletypeId: data.ruleType?.id,
        description: data.description ?? "",
        sourceId: data.source.id,
      };
    }
  }
  const form = useForm<CreateRuleRequest>({
    resolver: zodResolver(
      makeRuleSchema(
        source && "sourceFields" in source
          ? source.sourceFields.map((s) => s.name)
          : undefined,
        disableLinter,
      ),
    ),
    values,
    defaultValues: {
      description: "",
      dimension: "" as any,
      expression: "" as any,
      name: "",
      ruletypeId: "" as any,
      status: "" as any,
      type: "" as any,
      applicationType: "FIELD",
    },
  });

  const type = useWatch({ control: form.control, name: "applicationType" });
  const ruleKind = useWatch({ control: form.control, name: "type" });
  const onSubmit = (data: CreateRuleRequest) => {
    createMessageQuery.mutate(data);
  };
  return (
    <div className={className}>
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(onSubmit)}
          className="grid md:grid-cols-2 grid-cols-1 gap-3"
        >
          <FormField
            control={form.control}
            name="name"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Nombre</FormLabel>
                <FormControl>
                  <Input placeholder="Nombre" {...field} />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="dimension"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Dimensión de la regla</FormLabel>
                <FormControl>
                  <Dropdown
                    field={field}
                    label="Dimensión"
                    labels={RuleDimensionLabels}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="type"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Tipo de regla</FormLabel>
                <FormControl>
                  <Dropdown
                    field={field}
                    label="Tipo"
                    labels={RuleTypeLabels}
                    disabled={data !== undefined}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="status"
            render={({ field }) => (
              <FormItem>
                <FormLabel>Estado</FormLabel>
                <FormControl>
                  <Dropdown
                    field={field}
                    label="Estado"
                    labels={RuleStatusLabels}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="ruletypeId"
            render={({ field }) => (
              <FormItem className="md:col-span-2">
                <FormLabel>Tipo amigable de regla</FormLabel>
                <FormControl>
                  <ComboboxSearchOne<RuleType>
                    dataLabel="name"
                    fetchFn={(s) => unwrapApiResponsePromise(getRuleType(s))}
                    onDataChange={(n) => {
                      field.onChange(n?.id);
                    }}
                    queryParamName={"name"}
                    initialValue={data?.ruleType ?? undefined}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="applicationType"
            render={({ field }) => (
              <FormItem className="md:col-span-2">
                <FormLabel>Aplicación de la regla</FormLabel>
                <FormControl>
                  <RadioGroup
                    value={field.value}
                    onValueChange={field.onChange}
                    disabled={data !== undefined}
                  >
                    <div className="flex items-center gap-3">
                      <RadioGroupItem value={"FIELD"} id="r1" />
                      <Label htmlFor="r1">De campo</Label>
                    </div>

                    <div className="flex items-center gap-3">
                      <RadioGroupItem value={"SOURCE"} id="r2" />
                      <Label htmlFor="r2">De fuente</Label>
                    </div>

                    <div className="flex items-center gap-3">
                      <RadioGroupItem value={"PYTHON_FUN"} id="r3" />
                      <Label htmlFor="r3">De campo (Python fun)</Label>
                    </div>

                    <div className="flex items-center gap-3">
                      <RadioGroupItem value={"AI_FUN"} id="r4" />
                      <Label htmlFor="r4">De campo (AI fun)</Label>
                    </div>

                    <div className="flex items-center gap-3">
                      <RadioGroupItem value={"AI_ENRICHMENT"} id="r5" />
                      <Label htmlFor="r5">De campo (AI enrichment)</Label>
                    </div>

                  </RadioGroup>
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          {type === "SOURCE" ? (
            <FormField
              control={form.control}
              name="sourceId"
              disabled={data !== undefined} // The source cannot be changed because it wouldnt make sense, a source rule is tied to its source
              render={({ field }) => (
                <FormItem className="md:col-span-2">
                  <FormLabel>Fuente</FormLabel>
                  <FormControl>
                    <ComboboxSearchOne<SourceRelations>
                      dataLabel="name"
                      fetchFn={(s) => unwrapApiResponsePromise(getSources(s))}
                      onDataChange={(n) => {
                        field.onChange(n?.id);
                        setSource(n);
                      }}
                      queryParamName={"name"}
                      initialValue={source as SourceRelations | undefined}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
          ) : (
            <FormField
              control={form.control}
              name="sourceFieldIds"
              render={({ field }) => (
                <FormItem className="md:col-span-2">
                  <FormLabel>Campos</FormLabel>
                  <FormControl>
                    <ComboboxSearch<SourceFieldRelations>
                      dataLabel="name"
                      dataLabelFn={(s) => `${s.source.name} ==> ${s.name}`}
                      fetchFn={(s) =>
                        unwrapApiResponsePromise(getSourceFields(s))
                      }
                      onDataChange={(n) => {
                        field.onChange(n.map((s) => s.id));
                      }}
                      queryParamName={"name"}
                      //@ts-ignore
                      values={data?.sourceFields}
                      extraQueryParams={{ size: 100 }}
                    />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
          )}

          {type === "AI_ENRICHMENT" && (
            <>
              <FormField
                control={form.control}
                name="model"
                render={({ field }) => (
                  <FormItem className="md:col-span-2">
                    <FormLabel>Modelo de IA</FormLabel>
                    <FormControl>
                      <Input placeholder="gemini-2.5-pro" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />

              <FormField
                control={form.control}
                name="targetColumn"
                render={({ field }) => (
                  <FormItem className="md:col-span-2">
                    <FormLabel>Columna objetivo</FormLabel>
                    <FormControl>
                      <Input placeholder="nombre_columna" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
            </>
          )}

          {type === "AI_FUN" && (
            <>
              <FormField
                control={form.control}
                name="model"
                render={({ field }) => (
                  <FormItem className="md:col-span-2">
                    <FormLabel>Modelo de IA</FormLabel>
                    <FormControl>
                      <Input placeholder="gemini-2.5-pro" {...field} />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />

              {ruleKind === "DIAGNOSIS" && (
                <FormField
                  control={form.control}
                  name="contextFieldIds"
                  render={({ field }) => (
                    <FormItem className="md:col-span-2">
                      <FormLabel>Columnas de contexto</FormLabel>
                      <FormControl>
                        <ComboboxSearch<SourceFieldRelations>
                          dataLabel="name"
                          dataLabelFn={(s) => `${s.source.name} ==> ${s.name}`}
                          fetchFn={(s) => unwrapApiResponsePromise(getSourceFields(s))}
                          onDataChange={(n) => {
                            field.onChange(n.map((s) => s.id));
                          }}
                          queryParamName={"name"}
                          //@ts-ignore
                          values={data?.contextFields}
                          extraQueryParams={{ size: 100 }}
                        />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
              )}

              {ruleKind === "REMEDIATION" && (
                <FormField
                  control={form.control}
                  name="diagnosisRuleId"
                  render={({ field }) => (
                    <FormItem className="md:col-span-2">
                      <FormLabel>Regla de diagnóstico asociada</FormLabel>
                      <FormControl>
                        <ComboboxSearchOne<RuleRelations>
                          dataLabel="name"
                          fetchFn={(s) => {
                            s.set("type", "DIAGNOSIS");
                            return unwrapApiResponsePromise(getRules(s));
                          }}
                          onDataChange={(n) => {
                            field.onChange(n?.id ?? null);
                          }}
                          queryParamName={"name"}
                          initialValue={
                            data?.applicationType === "AI_FUN" && data.diagnosisRules?.length > 0
                              ? (data.diagnosisRules[0] as RuleRelations)
                              : undefined
                          }
                        />
                      </FormControl>
                      <FormMessage />
                    </FormItem>
                  )}
                />
              )}
            </>
          )}

          <FormField
            control={form.control}
            name="description"
            render={({ field }) => (
              <FormItem className="md:col-span-2">
                <FormLabel>Descripción</FormLabel>
                <FormControl>
                  <Textarea
                    placeholder="Descripción"
                    {...field}
                    className="resize-none"
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />

          <FormField
            control={form.control}
            name="expression"
            render={({ field }) => (
              <FormItem className="md:col-span-2 w-full">
                <FormLabel>Expresión</FormLabel>
                <FormControl>
                  <CodeMirror
                    value={field.value}
                    height="200px"
                    width="460px"
                    extensions={[
                      sql({ dialect: PostgreSQL, upperCaseKeywords: true }),
                      allowedSQLCompletions(
                        source && "sourceFields" in source
                          ? source.sourceFields.map((s) => s.name)
                          : undefined,
                      ),
                    ]}
                    onChange={field.onChange}
                    theme={gruvboxDark}
                    basicSetup={{ autocompletion: true, lintKeymap: true }}
                  />
                </FormControl>
                <FormMessage />
              </FormItem>
            )}
          />
          <div className="flex items-center gap-3">
            <Checkbox
              id="linterToggle"
              value={disableLinter ? "on" : "false"}
              onCheckedChange={(s) => setDisableLinter(s === true)}
            />
            <Label htmlFor="linterToggle">Desactivar linter</Label>
          </div>

          <Button
            type="submit"
            disabled={createMessageQuery.isPending}
            className="md:col-span-2"
          >
            {data ? "Editar" : "Crear"}
          </Button>
        </form>
      </Form>
    </div>
  );
}

const CONST_ALLOWED = [
  { label: "AND", type: "keyword" },
  { label: "OR", type: "keyword" },
  { label: "NOT", type: "keyword" },
  { label: "IN", type: "keyword" },
  { label: "SIMILAR TO", type: "keyword" },
  { label: "LIKE", type: "keyword" },
  { label: "CASE", type: "keyword" },
  { label: "WHEN", type: "keyword" },
  { label: "THEN", type: "keyword" },
  { label: "ELSE", type: "keyword" },
  { label: "END", type: "keyword" },
  { label: "TO_DATE", type: "function" },
  { label: "SIZE", type: "function" },
  { label: "LENGTH", type: "function" },
  { label: "UPPER", type: "function" },
  { label: "LOWER", type: "function" },
  { label: "DATE", type: "keyword" },
  { label: "NULL", type: "literal" },
  { label: "TRUE", type: "literal" },
  { label: "FALSE", type: "literal" },
  { label: ">", type: "operator" },
  { label: "<", type: "operator" },
  { label: ">=", type: "operator" },
  { label: "<=", type: "operator" },
  { label: "=", type: "operator" },
  { label: "<>", type: "operator" },
  { label: "+", type: "operator" },
  { label: "-", type: "operator" },
  { label: "*", type: "operator" },
  { label: "/", type: "operator" },
  { label: "%", type: "operator" },
];

const GENERIC_ALLOWED = [
  { label: "_FIELD_", type: "literal", detail: "Columna genérica" },
];

function allowedSQLCompletions(columns: string[] | undefined) {
  return autocompletion({
    override: [
      (context) => {
        const word = context.matchBefore(/\w*/);
        if (word?.from === word?.to && !context.explicit) return null;
        return {
          from: word ? word.from : context.pos,
          options: !columns
            ? [...CONST_ALLOWED, ...GENERIC_ALLOWED]
            : [
                ...CONST_ALLOWED,
                ...columns.map((s) => ({
                  label: s,
                  type: "literal",
                  detail: "Columna de la fuente",
                })),
              ],
          validFor: /^\w*$/,
        };
      },
    ],
  });
}
