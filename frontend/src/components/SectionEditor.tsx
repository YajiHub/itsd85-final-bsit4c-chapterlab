import { SECTION_LABEL, type Section } from '../lib/study'
import { inputClass } from '../lib/styles'

const MAX_ROWS = 12

/** Edit one study table's heading and cells. Kind and column count stay as generated. */
export function SectionEditor({
  section,
  index,
  errors,
  canRemove,
  onChange,
  onRemove,
}: {
  section: Section
  index: number
  errors: string[]
  canRemove: boolean
  onChange: (next: Section) => void
  onRemove: () => void
}) {
  const id = `section-${index}`
  const setCell = (r: number, c: number, value: string) =>
    onChange({ ...section, rows: section.rows.map((row, i) => (i === r ? row.map((cell, j) => (j === c ? value : cell)) : row)) })
  return (
    <fieldset className="min-w-0 space-y-4 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6" aria-describedby={errors.length ? `${id}-error` : undefined}>
      <legend className="rounded-lg bg-teal-50 px-3 py-1.5 text-sm font-semibold text-teal-900">{SECTION_LABEL[section.kind]}</legend>
      {errors.length > 0 && (
        <p id={`${id}-error`} role="alert" className="rounded-md bg-red-50 p-3 text-sm text-red-800">
          {errors.join(' ')}
        </p>
      )}
      <label className="block text-sm">
        Heading
        <input className={inputClass} required maxLength={120} value={section.heading} onChange={(e) => onChange({ ...section, heading: e.target.value })} />
      </label>
      {section.rows.map((row, r) => (
        <fieldset key={r} className="space-y-3 rounded-xl bg-slate-50 p-4">
          <legend className="sr-only">Row {r + 1}</legend>
          <div className="grid gap-3 sm:grid-cols-2">
            {row.map((cell, c) => (
              <label key={c} className="block text-sm">
                {section.columns[c]}
                <textarea className={inputClass} required rows={2} maxLength={300} value={cell} onChange={(e) => setCell(r, c, e.target.value)} />
              </label>
            ))}
          </div>
          {section.rows.length > 1 && (
            <button type="button" className="text-sm font-medium text-rose-700 hover:underline" onClick={() => onChange({ ...section, rows: section.rows.filter((_, i) => i !== r) })}>
              Remove row {r + 1}
            </button>
          )}
        </fieldset>
      ))}
      <div className="flex flex-wrap gap-4 text-sm font-medium">
        {section.rows.length < MAX_ROWS && (
          <button type="button" className="text-indigo-700 hover:underline" onClick={() => onChange({ ...section, rows: [...section.rows, section.columns.map(() => '')] })}>
            Add row
          </button>
        )}
        {canRemove && (
          <button type="button" className="text-rose-700 hover:underline" onClick={onRemove}>
            Remove this table
          </button>
        )}
      </div>
    </fieldset>
  )
}
