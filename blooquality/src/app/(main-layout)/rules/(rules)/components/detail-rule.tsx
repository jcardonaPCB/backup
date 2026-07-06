import type {
  RuleDimension,
  RuleStatus,
  RuleTypeType,
} from '@/lib/schema/enums';
import type {
  Rule,
  RuleRelations,
} from '@/lib/schema/rules/rule';
import { NormalLabel } from '@/components/shared/entity-detail/normal-label';
import { Label } from '@/components/ui/label';
import {
  RuleDimensionLabels,
  RuleStatusLabels,
  RuleTypeLabels,
} from '@/constants/enums';
import { sql, PostgreSQL } from '@codemirror/lang-sql';
import { gruvboxDark } from '@uiw/codemirror-theme-gruvbox-dark';
import CodeMirror from '@uiw/react-codemirror';


const labels: Labels<Rule> = {
  description: 'Descripción',
  dimension: 'Dimensión',
  expression: 'Expresión',
  id: 'ID',
  name: 'Nombre',
  status: 'Estado',
  type: 'Tipo',
  createdAt: 'Creado el',
  updatedAt: 'Actualizado el',
  applicationType: 'Aplicación',
  model: 'Modelo de IA'
};

const mapper = (k: keyof Rule, value: any) => {
  switch (k) {
    case 'dimension':
      return RuleDimensionLabels[value as RuleDimension];
    case 'status':
      return RuleStatusLabels[value as RuleStatus];
    case 'type':
      return RuleTypeLabels[value as RuleTypeType];
    default:
      return value;
  }
};

export function DetailRule({ rule }: { rule: RuleRelations }) {
  const { ruleType, expression, description, ...rest } = rule;
  return (
    <div className="grid md:grid-cols-2 grid-cols-1 gap-2">
      {Object.entries(rest).map(([key, value]) => (
        <NormalLabel<Rule>
          key={key}
          k={key as keyof Rule}
          label={labels[key as keyof Rule]}
          value={mapper(key as keyof Rule, value)}
        />
      ))}
      <NormalLabel
        k={'name'}
        label={'Tipo amigable de regla'}
        value={ruleType?.name ?? 'N/A'}
      />
      <NormalLabel
        k={'descripyion'}
        label={'Descripción'}
        value={description}
        className='md:col-span-2 col-span-1'
      />
      {
        
      }
      <Label htmlFor='code'>
        Expresión
      </Label>
      <CodeMirror
        id='code'
        value={expression}
        height="200px"
        width="460px"
        extensions={[sql({dialect: PostgreSQL})]}
        theme={gruvboxDark}
        className='md:col-span-2 mx-auto'
        readOnly
      />
    </div>
  );
}
