import type { components } from '../api/schema'
import { SECTION_LABEL } from '../lib/study'

type Pack = components['schemas']['PackOut']
type Section = NonNullable<Pack['sections']>[number]

type Leaf = { label: string; details: { name: string; value: string }[] }
type Branch = { title: string; kind: string; leaves: Leaf[] }

const BANDS = ['bg-series-1', 'bg-series-2', 'bg-series-3']

/** A row's leaf: its first cell, or "1. Next cell" when the first cell is only a step number. */
function rowLeaf(section: Section, row: string[]): Leaf {
  const [first = '', second = ''] = row
  const short = first.trim().length <= 3 && second
  const label = short ? `${first.trim().replace(/\.$/, '')}. ${second}` : first
  const details = section.columns
    .map((name, i) => ({ name, value: row[i] ?? '' }))
    .slice(short ? 2 : 1)
    .filter((d) => d.value.trim())
  return { label, details }
}

function mindMapBranches(pack: Pack): Branch[] {
  const branches: Branch[] = []
  if (pack.guide.length)
    branches.push({
      title: 'Key concepts',
      kind: 'Concept guide',
      leaves: pack.guide.map((c) => ({ label: c.label, details: [{ name: '', value: c.description }] })),
    })
  for (const section of pack.sections ?? [])
    branches.push({
      title: section.heading,
      kind: SECTION_LABEL[section.kind],
      leaves: section.rows.map((row) => rowLeaf(section, row)),
    })
  return branches
}

/** The pack as a map: its title in the middle, the concept guide and each study table as branches. */
export function MindMap({ pack }: { pack: Pack }) {
  const branches = mindMapBranches(pack)
  return (
    <section aria-labelledby="mind-map-title">
      <h2 id="mind-map-title" className="sr-only">Mind map</h2>
      <p className="mb-6 max-w-prose text-sm text-slate-600">
        Every idea in this pack at a glance. Open an item to see what the pack says about it.
      </p>
      <div className="flex flex-col items-center">
        <div className="max-w-xl rounded-2xl bg-panel px-6 py-4 text-center text-white shadow-sm">
          <p className="text-lg font-semibold leading-snug">{pack.title}</p>
          {pack.sourceLabel && <p className="mt-1 text-sm text-paper/80">{pack.sourceLabel}</p>}
        </div>
        <div className="h-6 w-px bg-slate-300" aria-hidden="true" />
      </div>
      <ul className="grid gap-5 border-t-2 border-slate-200 pt-6 md:grid-cols-2 xl:grid-cols-3">
        {branches.map((branch, index) => (
          <li key={index} className="min-w-0">
            <div role="group" aria-label={branch.title} className="overflow-hidden rounded-2xl border border-line bg-surface">
              <div className={`h-1.5 ${BANDS[index % BANDS.length]}`} aria-hidden="true" />
              <div className="px-5 pb-2 pt-4">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{branch.kind}</p>
                <h3 className="mt-1 break-words font-semibold leading-snug text-ink">{branch.title}</h3>
              </div>
              <ul className="mx-5 mb-4 border-l border-slate-200">
                {branch.leaves.map((leaf, i) => (
                  <li key={i} className="relative pl-4">
                    <span className="absolute left-0 top-[1.15rem] h-px w-3 bg-slate-200" aria-hidden="true" />
                    <details className="group py-1.5">
                      <summary className="cursor-pointer list-none rounded-lg px-2 py-1.5 text-sm font-medium text-slate-800 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700 [&::-webkit-details-marker]:hidden">
                        <span className="mr-1.5 inline-block text-slate-400 transition-transform group-open:rotate-90" aria-hidden="true">›</span>
                        <span>{leaf.label}</span>
                      </summary>
                      {leaf.details.length > 0 && (
                        <dl className="ml-2 mt-1 space-y-1.5 border-l-2 border-teal-200 pl-3 text-sm leading-6 text-slate-700">
                          {leaf.details.map((d, j) => (
                            <div key={j}>
                              {d.name && <dt className="text-xs font-semibold text-slate-500">{d.name}</dt>}
                              <dd className="whitespace-pre-wrap break-words">{d.value}</dd>
                            </div>
                          ))}
                        </dl>
                      )}
                    </details>
                  </li>
                ))}
              </ul>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
