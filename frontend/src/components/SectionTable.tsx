import { SECTION_LABEL, type Section, type SectionKind } from '../lib/study'

const KIND_BADGE: Partial<Record<SectionKind, string>> = {
  must_memorize: 'bg-amber-100 text-amber-900',
  rapid_revision: 'bg-indigo-100 text-indigo-900',
  language_guide: 'bg-emerald-100 text-emerald-900',
}

/** One adaptive study section: a real table on wide screens, stacked cards on phones. */
export function SectionTable({ section }: { section: Section }) {
  const ids = section.paragraphIds ?? []
  const badgeClass = KIND_BADGE[section.kind] ?? 'bg-teal-50 text-teal-900'
  return (
    <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
      <div className="border-b border-slate-200 px-5 py-5 sm:px-7">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-xl font-semibold">{section.heading}</h2>
          <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${badgeClass}`}>
            {SECTION_LABEL[section.kind]}
          </span>
        </div>
        {ids.length > 0 && (
          <p className="mt-1 text-sm text-slate-600">
            From paragraph{ids.length > 1 ? 's' : ''} {ids.join(', ')}
          </p>
        )}
      </div>
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full border-collapse text-left text-sm">
          <thead className="bg-slate-50">
            <tr>
              {section.columns.map((column, index) => (
                <th key={index} scope="col" className="px-5 py-3 font-semibold text-slate-900 first:pl-7 last:pr-7">
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {section.rows.map((row, r) => (
              <tr key={r} className="align-top">
                {row.map((cell, c) =>
                  c === 0 ? (
                    <th key={c} scope="row" className="px-5 py-3 pl-7 font-semibold text-teal-900">
                      {cell}
                    </th>
                  ) : (
                    <td key={c} className="whitespace-pre-wrap break-words px-5 py-3 leading-6 text-slate-700 last:pr-7">
                      {cell}
                    </td>
                  ),
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="divide-y divide-slate-200 md:hidden">
        {section.rows.map((row, r) => (
          <li key={r} className="px-5 py-4">
            <p className="font-semibold text-teal-900">{row[0]}</p>
            <dl className="mt-2 space-y-2">
              {row.slice(1).map((cell, c) => (
                <div key={c}>
                  <dt className="text-xs font-semibold text-slate-500">{section.columns[c + 1]}</dt>
                  <dd className="whitespace-pre-wrap break-words leading-6 text-slate-700">{cell}</dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ul>
    </section>
  )
}
