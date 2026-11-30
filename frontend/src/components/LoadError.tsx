import { Link } from 'react-router-dom'
import { errorMessage } from '../lib/errors'
import { isNotFound } from '../lib/study'
import { buttonClass } from '../lib/styles'
import { Button } from './Button'
import { PageHeader } from './PageHeader'

type Props = {
  error: unknown
  /** e.g. "Study pack" -> "Study pack not found". */
  thing: string
  onRetry: () => void
  back: { to: string; label: string }
}

/** Full-page load failure: 404 gets a "not found" message, anything else a retry button. */
export function LoadError({ error, thing, onRetry, back }: Props) {
  const notFound = isNotFound(error)
  return (
    <>
      <PageHeader title={notFound ? `${thing} not found` : thing} />
      <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-6 text-red-800">
        <p>
          {notFound
            ? `This ${thing.toLowerCase()} does not exist or was deleted.`
            : errorMessage(error, `Could not load the ${thing.toLowerCase()}.`)}
        </p>
        <div className="mt-3 flex gap-3">
          {!notFound && (
            <Button variant="secondary" onClick={onRetry}>
              Try again
            </Button>
          )}
          <Link to={back.to} className={buttonClass('secondary')}>
            {back.label}
          </Link>
        </div>
      </div>
    </>
  )
}
