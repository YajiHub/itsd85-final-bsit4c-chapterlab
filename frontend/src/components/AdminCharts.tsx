import { useState, type ReactNode } from 'react'

export type Series = { key: string; label: string; color: string; values: number[] }

const SERIES_BG: Record<string, string> = {
  '1': 'bg-series-1',
  '2': 'bg-series-2',
  '3': 'bg-series-3',
}

function dayLabel(day: string, long = false) {
  return new Date(`${day}T00:00:00`).toLocaleDateString(undefined, long ? { weekday: 'short', month: 'short', day: 'numeric' } : { month: 'short', day: 'numeric' })
}

/** A rounded upper bound with an even midpoint, so the grid lines land on whole numbers. */
function niceMax(value: number) {
  if (value <= 4) return 4
  const step = 10 ** Math.floor(Math.log10(value))
  const top = [1, 2, 2.5, 5, 10].map((m) => m * step).find((n) => n >= value) ?? value
  return top % 2 ? top + 1 : top
}

export function StatTile({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <p className="text-sm text-slate-600">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{value}</p>
      {note && <p className="mt-1 text-xs text-slate-600">{note}</p>}
    </div>
  )
}

export function ChartCard({ title, note, children }: { title: string; note?: ReactNode; children: ReactNode }) {
  return (
    <section aria-label={title} className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <h3 className="font-semibold text-slate-900">{title}</h3>
      {note && <p className="mt-0.5 text-sm text-slate-600">{note}</p>}
      <div className="mt-4">{children}</div>
    </section>
  )
}

/**
 * Daily bar chart. "stacked" adds the series into one column per day; "grouped" sets them side by
 * side. Hover or focus a day for its numbers; the table below repeats every value.
 */
export function DailyBars({ days, series, mode = 'stacked', unit }: { days: string[]; series: Series[]; mode?: 'stacked' | 'grouped'; unit: string }) {
  const [active, setActive] = useState<number | null>(null)
  const totals = days.map((_, i) => series.reduce((sum, s) => sum + s.values[i], 0))
  const peak = mode === 'stacked' ? Math.max(0, ...totals) : Math.max(0, ...series.flatMap((s) => s.values))
  const max = niceMax(peak)
  const labelEvery = days.length > 7 ? Math.ceil(days.length / 5) : 1
  return (
    <div>
      {series.length > 1 && (
        <ul className="mb-3 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-700" aria-label="Legend">
          {series.map((s) => (
            <li key={s.key} className="flex items-center gap-1.5">
              <span aria-hidden="true" className={`size-2.5 rounded-sm ${SERIES_BG[s.color]}`} />
              {s.label}
            </li>
          ))}
        </ul>
      )}
      <div className="relative flex">
        <div aria-hidden="true" className="flex h-40 w-8 shrink-0 flex-col justify-between pr-1.5 text-right text-xs tabular-nums text-slate-500">
          <span className="-translate-y-1/2">{max}</span>
          <span>{max / 2}</span>
          <span className="translate-y-1/2">0</span>
        </div>
        <div className="relative h-40 min-w-0 flex-1">
          <div aria-hidden="true" className="absolute inset-0 flex flex-col justify-between">
            <div className="border-t border-slate-200" />
            <div className="border-t border-dashed border-slate-200" />
            <div className="border-t border-slate-400" />
          </div>
          <div className="absolute inset-0 flex items-end gap-0.5">
            {days.map((day, i) => (
              <button
                key={day}
                type="button"
                className="group relative flex h-full min-w-0 flex-1 items-end justify-center gap-0.5 rounded-sm outline-offset-2 hover:bg-slate-100/70 focus-visible:bg-slate-100/70"
                aria-label={`${dayLabel(day, true)}: ${series.map((s) => `${s.label} ${s.values[i]}`).join(', ')}`}
                onMouseEnter={() => setActive(i)}
                onMouseLeave={() => setActive(null)}
                onFocus={() => setActive(i)}
                onBlur={() => setActive(null)}
              >
                {mode === 'stacked' ? (
                  <span className="flex w-full max-w-6 flex-col-reverse gap-[2px]" style={{ height: `${(totals[i] / max) * 100}%` }}>
                    {series.map((s, k) =>
                      s.values[i] > 0 ? (
                        <span
                          key={s.key}
                          className={`block w-full ${SERIES_BG[s.color]} ${k === series.findLastIndex((x) => x.values[i] > 0) ? 'rounded-t-[4px]' : ''}`}
                          style={{ flexGrow: s.values[i], flexBasis: 0, minHeight: 2 }}
                        />
                      ) : null,
                    )}
                  </span>
                ) : (
                  series.map((s) => (
                    <span
                      key={s.key}
                      className={`block w-full max-w-3 rounded-t-[4px] ${SERIES_BG[s.color]}`}
                      style={{ height: `${(s.values[i] / max) * 100}%`, minHeight: s.values[i] > 0 ? 2 : 0 }}
                    />
                  ))
                )}
              </button>
            ))}
          </div>
          {active !== null && (
            <div
              role="status"
              className="pointer-events-none absolute -top-2 z-10 w-max min-w-36 -translate-y-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm shadow-lg"
              style={{ left: `${((active + 0.5) / days.length) * 100}%`, transform: `translate(${active < days.length / 2 ? '-20%' : '-80%'}, -100%)` }}
            >
              <p className="font-medium text-slate-900">{dayLabel(days[active], true)}</p>
              {series.map((s) => (
                <p key={s.key} className="flex items-center justify-between gap-4 text-slate-700">
                  <span className="flex items-center gap-1.5">
                    <span aria-hidden="true" className={`size-2 rounded-sm ${SERIES_BG[s.color]}`} />
                    {s.label}
                  </span>
                  <span className="tabular-nums text-slate-900">{s.values[active]}</span>
                </p>
              ))}
            </div>
          )}
        </div>
      </div>
      <div aria-hidden="true" className="ml-8 mt-1.5 flex gap-0.5 text-xs text-slate-500">
        {days.map((day, i) => (
          <span key={day} className={`min-w-0 flex-1 overflow-visible whitespace-nowrap ${i === days.length - 1 ? 'flex justify-end' : 'text-center'}`}>
            {(days.length - 1 - i) % labelEvery === 0 ? dayLabel(day) : ''}
          </span>
        ))}
      </div>
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-slate-600">Show as table</summary>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left tabular-nums">
            <thead className="text-slate-600">
              <tr>
                <th className="py-1 pr-3 font-medium">Day</th>
                {series.map((s) => (
                  <th key={s.key} className="py-1 pr-3 text-right font-medium">
                    {s.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {days.map((day, i) => (
                <tr key={day} className="border-t border-slate-200">
                  <td className="py-1 pr-3">{dayLabel(day)}</td>
                  {series.map((s) => (
                    <td key={s.key} className="py-1 pr-3 text-right">
                      {s.values[i]}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-1 text-xs text-slate-500">Counts of {unit} per day, in your time zone.</p>
        </div>
      </details>
    </div>
  )
}

/** Parts of one total as labelled horizontal bars (provider share, failure outcomes). */
export function ShareBars({ items, empty, color = '1' }: { items: { name: string; count: number }[]; empty: string; color?: string }) {
  const total = items.reduce((sum, item) => sum + item.count, 0)
  if (total === 0) return <p className="text-sm text-slate-600">{empty}</p>
  return (
    <ul className="space-y-2.5">
      {items.map((item) => (
        <li key={item.name}>
          <div className="flex justify-between gap-3 text-sm">
            <span className="text-slate-800">{item.name.replaceAll('_', ' ')}</span>
            <span className="tabular-nums text-slate-600">
              {item.count} · {Math.round((item.count / total) * 100)}%
            </span>
          </div>
          <div className="mt-1 h-2 rounded-full bg-slate-100">
            <div className={`h-2 rounded-full ${SERIES_BG[color]}`} style={{ width: `${(item.count / total) * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  )
}
