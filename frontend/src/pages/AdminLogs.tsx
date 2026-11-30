import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import { Button } from '../components/Button'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import { inputClass } from '../lib/styles'

type StatusFilter = '' | 'ok' | 'client_error' | 'rate_limited' | 'server_error'

function statusBadge(status: number) {
  if (status >= 500) return 'bg-red-100 text-red-900'
  if (status === 429) return 'bg-amber-100 text-amber-950'
  if (status >= 400) return 'bg-slate-100 text-slate-800'
  return 'bg-teal-100 text-teal-950'
}

export function AdminLogs() {
  const [status, setStatus] = useState<StatusFilter>('')
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const query = useQuery({
    queryKey: ['administration', 'logs', status, q, page],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/admin/logs', {
        params: { query: { page, limit: 25, q: q || undefined, status: status || undefined } },
      })
      if (error || !data) throw error || new Error('Could not load request logs.')
      return data
    },
  })

  return (
    <>
      <form
        className="mb-5 flex flex-wrap gap-2 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5"
        role="search"
        onSubmit={(event) => {
          event.preventDefault()
          setQ(search.trim())
          setPage(1)
        }}
      >
        <label htmlFor="log-status" className="sr-only">
          Response type
        </label>
        <select
          id="log-status"
          className={`${inputClass} sm:!w-auto`}
          value={status}
          onChange={(event) => {
            setStatus(event.target.value as StatusFilter)
            setPage(1)
          }}
        >
          <option value="">All responses</option>
          <option value="ok">Successful</option>
          <option value="client_error">Client errors (4xx)</option>
          <option value="rate_limited">Rate limited (429)</option>
          <option value="server_error">Server errors (5xx)</option>
        </select>
        <label htmlFor="log-search" className="sr-only">
          Search route or email
        </label>
        <input
          className={`${inputClass} min-w-0 flex-1`}
          id="log-search"
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search route or email"
        />
        <Button type="submit">Search</Button>
      </form>
      {query.isPending ? (
        <Spinner label="Loading request logs" />
      ) : query.isError ? (
        <div role="alert">
          <p>{errorMessage(query.error, 'Could not load request logs.')}</p>
          <Button onClick={() => query.refetch()}>Try again</Button>
        </div>
      ) : (
        <>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold">Request logs</h2>
            <p className="text-sm text-slate-600">
              {query.data.meta.total} {query.data.meta.total === 1 ? 'request' : 'requests'} in the last 14 days
            </p>
          </div>
          {query.data.data.length === 0 && <p className="rounded-xl border border-dashed border-slate-300 bg-white py-10 text-center text-slate-600">No matching requests.</p>}
          <ul className="divide-y divide-slate-200 overflow-hidden rounded-2xl border border-slate-200 bg-white empty:hidden">
            {query.data.data.map((log) => (
              <li key={log.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-5 py-3 text-sm">
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold tabular-nums ${statusBadge(log.status)}`}>{log.status}</span>
                <span className="min-w-0 flex-1 break-all font-mono text-xs">
                  <span className="font-semibold">{log.method}</span> {log.route}
                </span>
                <span className="tabular-nums text-slate-600">{log.durationMs} ms</span>
                <span className="basis-full text-xs text-slate-600 sm:basis-auto">
                  {new Date(log.at).toLocaleString()} · {log.userEmail ?? 'Signed out'}
                </span>
              </li>
            ))}
          </ul>
          <nav aria-label="Pagination" className="mt-4 flex items-center justify-between gap-3">
            <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
              Previous
            </Button>
            <p>
              Page {page} of {Math.max(1, query.data.meta.total_pages)}
            </p>
            <Button variant="secondary" disabled={page >= query.data.meta.total_pages} onClick={() => setPage(page + 1)}>
              Next
            </Button>
          </nav>
        </>
      )}
    </>
  )
}
