import { type RefinementCtx, z } from 'zod';
import { ruleApplicationValues, ruleDimensionValues, ruleStatusValues, ruleTypeEnumValues, type RuleDimension, type RuleStatus, type RuleTypeType, type RuleApplicationType } from '../enums';
import type { RuleType } from './rule-type';
import { paginationSchema } from '../types';
import type { SourceField } from '../parametization/source-field';
import { Parser } from 'node-sql-parser';
import type { Source } from '../parametization/source';

const parser = new Parser();
const ALLOWED_OPS = [
  "=", "<", ">", "<=", ">=", "<>", "!=", "LIKE", "ILIKE", "~", "~*", "IN", "AND", "OR", "IS", "IS NOT", "SIMILAR TO", "NOT SIMILAR TO", "NOT IN",
  "BETWEEN", "NOT", "+", "-", "*", "/", "%"
];

const ALLOWED_FUNCS = ["TO_DATE", "SPLIT", "SIZE", "LENGTH", "UPPER", "LOWER", "NOT"]

type ASTContext = {
  fields?: string[];
  disableLinter?: boolean
}

/**
 * Validates the rule (WHERE clausule) so the subset of features we defined are ok and no unsupported operations are passed,
 * this is recursive, in small quantities should'nt be an issue tbh, this is a much more simpler approach than iterate normally through the AST
 * @param node Is the node-sql-parser AST, any type because the docs dont specify, as an AST has a right and a left component and should be traversed to the leaves
 * to determine the "correctness" of the expression
 * @param ctx Zod ctx to retrieve error codes and messages for the validator
 * @returns a boolean, true means the rule is ok false otherwise
 * @todo This should be a good implementation for the time being, surely it doesnt cover edge cases, but is a good start, i decided to omit syntax error message for being too large
 */
function validateRule(node: any, ctx: RefinementCtx, astCtx: ASTContext): boolean {
  switch (node.type) {
    case "function": {
      // This case is strange, expressions like "NOT (_FIELD_ SIMILAR TO 'REGEX')" are taken as functions, so, just "unwrap" them
      return node.args.value.every((arg: any) => validateRule(arg, ctx, astCtx)) && // This are the args (eg, from the expression: "TO_DATE(_FIELD_, 'd/M/yyyy')" the 2 args)
        validateRule(node.name.name[0], ctx, astCtx) // this should be the function name
    }
    case "binary_expr": {
      if (!ALLOWED_OPS.includes(node.operator.toUpperCase())) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["expression"],
          message: `El operador ${node.operator} no está permitido`
        })
        return false
      }


      // "Similar to" needs the right operand to be a constant string
      if (node.operator.toUpperCase() === "SIMILAR TO" && node.right.type !== "single_quote_string") {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["expression"],
          message: `SIMILAR TO debe compararse a una cadena de texto (regexexpr)`,
        });
        return false;
      }
      return validateRule(node.left, ctx, astCtx) && validateRule(node.right, ctx, astCtx)
    }

    case "unary_expr": {
      if (node.operator.toUpperCase() !== "NOT") {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["expression"],
          message: `El operador ${node.operator} no está permitido`
        })
        return false
      }
      return validateRule(node.expr, ctx, astCtx);
    }

    case "number":
    case "string":
    case "bool":
    case "expr_list":
    case "null":
    case "single_quote_string":
    case "date":
      return true

    case "column_ref": {
      if (!astCtx.fields) {
        if (node.column.expr.value !== "_FIELD_") {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ["expression"],
            message: `Solo se soporta la referencia a una columna genérica llamada "_FIELD_"`
          })
          return false
        }
      }
      else {
        if (!astCtx.fields.includes(node.column.expr.value)) {
          ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ["expression"],
            message: astCtx.fields.length < 10 ? `Las columnas permitidas son: ${astCtx.fields.join(", ")}`
              : `La columna ${node.column.expr.value} no pertenece a la fuente seleccionada`
          })
          return false
        }
      }
      return true
    }


    case "case":
      return node.args.every((arg: any) => validateRule(arg, ctx, astCtx));

    case "when":
      return validateRule(node.cond, ctx, astCtx) && validateRule(node.result, ctx, astCtx)

    case "else":
      return validateRule(node.result, ctx, astCtx)

    case "select": {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["expression"],
        message: `Las subqueries no están permitidas`
      })
      return false
    }

    default: {
      // There should end function names
      if (ALLOWED_FUNCS.includes(node.value?.toUpperCase())) {
        return true
      }
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["expression"],
        message: node.value ? `"${node.value}" no está permitido` : `La expresión contiene una función no reconocida`
      })
      return false
    }

  }
}

function refineRule(val: any, ctx: RefinementCtx, astCtx: ASTContext) {
  if (astCtx.disableLinter) {
    return
  }
  const { expression, type } = val
  let sql: string
  if (!type || type === 'DIAGNOSIS') {
    sql = `SELECT * from dummy WHERE ${expression}`
  } else {
    sql = `UPDATE dummy set _FIELD_ = ${expression}`
  }
  let ast: any; // I would like to include the type but the docs doesnt say anything concrete and the AST type is too loose
  try {
    ast = parser.astify(sql, { database: "Postgresql" })
  }
  catch (_err) {
    ctx.addIssue({
      code: z.ZodIssueCode.custom,
      path: ["expression"],
      message: `Regla inválida`,
    });
    return
  }

  const parsedExpr = type === 'DIAGNOSIS' ? ast?.where : ast.set[0].value; // set is an array due to the ability of putting many columns in the sql, here is only 1 guarantee

  if (!parsedExpr) {
    ctx.addIssue({
      code: z.ZodIssueCode.custom,
      path: ["expression"],
      message: "La regla no tiene una expresión válida",
    });
    return;
  }

  if (!validateRule(parsedExpr, ctx, astCtx)) {
    ctx.addIssue({
      code: z.ZodIssueCode.custom,
      path: ["expression"],
      message: "La regla contiene expresiones no permitidas",
    });
  }
}

export type Rule = {
  id: number;
  name: string;
  description: string | null;
  expression: string;
  dimension: RuleDimension;
  type: RuleTypeType;
  status: RuleStatus;
  createdAt: Date
  updatedAt: Date
  applicationType: RuleApplicationType,
  model: string | null
};

export type RuleRelations = Rule & ({
  ruleType: RuleType | null
}) & ({
  source: Source;
  applicationType: 'SOURCE'
} | { sourceFields: SourceField[]; applicationType: 'FIELD' }
  | { sourceFields: SourceField[]; applicationType: 'PYTHON_FUN' } 
  | { sourceFields: SourceField[]; applicationType: 'AI_FUN'; model: string | null; contextFields: SourceField[]; diagnosisRules: Rule[] }
  | { sourceFields: SourceField[]; applicationType: 'AI_ENRICHMENT'; model: string | null; targetColumn: string })


export type CreateRuleRequest = z.infer<ReturnType<typeof makeRuleSchema>>

export const makeRuleSchema = (fields: string[] | undefined, disable: boolean = false) => {
  const createBaseRuleSchema = z.object({
    name: z.string().nonempty({
      message: 'El nombre de la regla debe ser único y no vacio',
    }),
    description: z.string().optional(),
    expression: z.string({ message: 'La expression de la regla es requerida' }).nonempty({
      message: 'La expresión de la regla no puede estar vacía'
    }),
    dimension: z.enum(ruleDimensionValues, { message: 'La dimensión debe estar presente y ser un valor válido' }),
    ruletypeId: z.number().positive({ message: 'El tipo debe existir y ser válido ' }).optional(),
    type: z.enum(ruleTypeEnumValues, { message: 'El tipo de regla no puede estar vacio' }),
    status: z.enum(ruleStatusValues, { message: 'El estado no puede estar vacio' }),
    applicationType: z.enum(ruleApplicationValues).default('FIELD'),
  })

  const createFieldRule = createBaseRuleSchema.extend({
    applicationType: z.literal('FIELD'),
    sourceFieldIds: z.number().array(),
  })

  const createPythonFunRule = createBaseRuleSchema.extend({
    applicationType: z.literal('PYTHON_FUN'),
    sourceFieldIds: z.number().array(),
  })

  const createSourceRule = createBaseRuleSchema.extend({
    applicationType: z.literal('SOURCE'),
    sourceId: z.number({ message: "La fuente debe existir" }).positive()
  })

  const createAiFunRule = createBaseRuleSchema.extend({
    applicationType: z.literal('AI_FUN'),
    sourceFieldIds: z.number().array(),
    model: z.string().nonempty({ message: "El modelo de IA no puede estar vacio" }),
    contextFieldIds: z.number().array().optional().default([]),
    diagnosisRuleId: z.number().optional().nullable(),
  })

  const createAiEnrichmentRule = createBaseRuleSchema.extend({
    applicationType: z.literal('AI_ENRICHMENT'),
    sourceFieldIds: z.number().array(),
    targetColumn: z.string().nonempty({ message: "La columna objetivo no puede estar vacia" }),
    model: z.string().nonempty({ message: "El modelo de IA no puede estar vacio" }),
  })

  return z.discriminatedUnion("applicationType", [
    createFieldRule,
    createSourceRule,
    createPythonFunRule,
    createAiFunRule,
    createAiEnrichmentRule,
  ]).superRefine((val, ctx) => {
    refineRule(val, ctx, { fields, disableLinter: disable })
  })
}

export const _getRuleSchema = z.object({
  id: z.coerce.number().optional()
    .transform((val) => (val === 0 ? undefined : val))
    .pipe(z.number().optional()),
  name: z.string().optional(),
  type: z.enum(ruleTypeEnumValues).optional(),
  status: z.enum(ruleStatusValues).optional(),
})

export type RuleFilters = z.infer<typeof _getRuleSchema>
export const getRuleSchema = _getRuleSchema.partial().merge(paginationSchema)