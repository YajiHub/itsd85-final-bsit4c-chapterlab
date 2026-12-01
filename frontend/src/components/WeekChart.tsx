import type { ReviewSummary } from '../lib/practice'
import { plural } from '../lib/styles'

const weekday = new Intl.DateTimeFormat(undefined, { weekday: 'short' })

/** Review questions due on each of the next seven days, today highlighted. */
export function WeekChart({ days }: { days: ReviewSummary['upcoming'] }) {
  const max = Math.max(1, ...days.map((d) => d.count))
  return (
    <figure>
      <figcaption className="mb-2 text-sm font-semibold text-ink">Next 7 days</figcaption>
      <ol className="flex h-28 items-end gap-2" aria-label="Questions due each day">
        {days.map((day, i) => {
          const date = new Date(`${day.day}T12:00:00`)
          const name = i === 0 ? 'Today' : weekday.format(date)
          return (
            <li key={day.day} className="flex h-full flex-1 flex-col items-center justify-end gap-1">
              <span className="text-xs tabular-nums text-slate-600">{day.count || ''}</span>
              <span
                className={`w-full rounded-t-md ${i === 0 ? 'bg-brand' : 'bg-teal-200'}`}
                style={{ height: `${day.count ? Math.max(8, (day.count / max) * 72) : 2}px` }}
                aria-hidden="true"
              />
              <span className="text-xs text-slate-600">{name}</span>
              <span className="sr-only">: {plural(day.count, 'question')}</span>
            </li>
          )
        })}
      </ol>
    </figure>
  )
}
