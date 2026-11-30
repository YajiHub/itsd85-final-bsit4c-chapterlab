import { withoutMarkup } from '../lib/headings'

/** The cited paragraph with the quoted span wrapped in <mark>. */
export function SourcePassage({ paragraphId, passage: raw, quote: rawQuote }: { paragraphId: number; passage: string; quote: string }) {
  const passage = withoutMarkup(raw)
  const quote = withoutMarkup(rawQuote)
  const at = quote ? passage.indexOf(quote) : -1
  return (
    <figure className="space-y-2">
      <figcaption className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-teal-900">Source · Paragraph {paragraphId}</figcaption>
      <blockquote className="rounded-r-xl border-l-4 border-teal-300 bg-slate-50 p-4 text-sm leading-7 text-slate-800">
        {at < 0 ? (
          <>
            <p>{passage}</p>
            <p className="mt-2">
              Quote: <mark className="rounded-sm bg-highlight text-slate-950">{quote}</mark>
            </p>
          </>
        ) : (
          <p>
            {passage.slice(0, at)}
            <mark className="rounded-sm bg-highlight text-slate-950">{quote}</mark>
            {passage.slice(at + quote.length)}
          </p>
        )}
      </blockquote>
    </figure>
  )
}
