const LABELS = { pdf: 'PDF', docx: 'DOC', text: 'TXT', web: 'SRC', notes: 'NOTE' } as const
const TONES = {
  pdf: 'bg-rose-50 text-rose-800',
  docx: 'bg-indigo-50 text-indigo-700',
  text: 'bg-slate-100 text-slate-700',
  web: 'bg-teal-50 text-teal-800',
  notes: 'bg-amber-50 text-amber-900',
} as const

/** Small file-type badge so materials are recognisable at a glance (not by colour alone). */
export function KindIcon({ kind }: { kind: keyof typeof LABELS }) {
  return (
    <span className={`grid h-10 w-9 shrink-0 place-items-center rounded-lg text-[0.62rem] font-bold tracking-wide ${TONES[kind]}`} aria-hidden="true">
      {LABELS[kind]}
    </span>
  )
}
