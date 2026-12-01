import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import { useAuth } from '../auth'
import { Button } from '../components/Button'
import { useConfirm } from '../components/ConfirmDialog'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import { inputClass } from '../lib/styles'
import { toast } from '../lib/toast'
import { NewAccountForm, ResetPassword } from './AdminAccountTools'
import { AdminHealth } from './AdminHealth'
import { AdminLogs } from './AdminLogs'
import { AdminOverview } from './AdminOverview'

const TABS = { overview: 'Overview', health: 'System health', accounts: 'Accounts', runs: 'Generation activity', reports: 'Reported issues', logs: 'Request logs' } as const
type Tab = keyof typeof TABS
type ReportStatusFilter = '' | 'open' | 'resolved'
type RunOutcomeFilter = '' | 'success' | 'running' | 'timeout' | 'quota' | 'invalid_output' | 'unavailable'

export default function Admin() {
  const { user } = useAuth()
  const [confirmDialog, confirm] = useConfirm()
  const [view, setView] = useState<Tab>('overview')
  const [search, setSearch] = useState('')
  const [q, setQ] = useState('')
  const [reportStatus, setReportStatus] = useState<ReportStatusFilter>('')
  const [runOutcome, setRunOutcome] = useState<RunOutcomeFilter>('')
  const [page, setPage] = useState(1)
  const queryClient = useQueryClient()
  const query = useQuery({
    queryKey: ['administration', view, q, page, view === 'reports' ? reportStatus : '', view === 'runs' ? runOutcome : ''],
    enabled: view !== 'overview' && view !== 'logs' && view !== 'health',
    queryFn: async () => {
      const result =
        view === 'accounts'
          ? await api.GET('/api/v1/admin/accounts', { params: { query: { page, q: q || undefined } } })
          : view === 'runs'
            ? await api.GET('/api/v1/admin/generation-runs', {
                params: { query: { page, q: q || undefined, outcome: runOutcome || undefined } },
              })
            : await api.GET('/api/v1/admin/reports', {
                params: { query: { page, q: q || undefined, status: reportStatus || undefined } },
              })
      if (result.error || !result.data) throw result.error || new Error('Could not load records.')
      return result.data
    },
  })
  const changeStatus = useMutation({
    mutationFn: async ({ id, enabled }: { id: string; enabled: boolean }) => {
      const { error } = await api.PATCH('/api/v1/admin/accounts/{account_id}', {
        params: { path: { account_id: id } },
        body: { enabled },
      })
      if (error) throw error
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['administration'] }),
  })
  const forceSignOut = useMutation({
    mutationFn: async (id: string) => {
      const { error } = await api.POST('/api/v1/admin/accounts/{account_id}/signout', {
        params: { path: { account_id: id } },
      })
      if (error) throw error
    },
    onSuccess: () => {
      toast({ tone: 'info', title: 'Account signed out on all devices' })
    },
  })
  const handleForceSignOut = async (id: string, email: string) => {
    const ok = await confirm({
      title: 'Sign out account?',
      body: `End all active sessions for ${email} across every device?`,
      confirmLabel: 'Sign out',
      tone: 'danger',
    })
    if (ok) forceSignOut.mutate(id)
  }
  const resolve = useMutation({
    mutationFn: async ({ id, resolved }: { id: string; resolved: boolean }) => {
      const { error } = await api.PATCH('/api/v1/admin/reports/{report_id}', {
        params: { path: { report_id: id } },
        body: { resolved },
      })
      if (error) throw error
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['administration'] }),
  })
  return (
    <>
      {confirmDialog}
      <PageHeader title="Administration" />
      <p className="mb-6 max-w-prose leading-6 text-slate-600">Follow usage and service health, manage account access, and review reported study material issues.</p>
      <div aria-label="Administrative views" className="mb-5 flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-white p-1.5 sm:w-fit">
        {(Object.keys(TABS) as Tab[]).map((tab) => (
          <Button
            key={tab}
            variant={view === tab ? 'primary' : 'secondary'}
            className={view === tab ? 'shadow-sm' : '!border-transparent !bg-transparent'}
            aria-pressed={view === tab}
            onClick={() => {
              setView(tab)
              setPage(1)
            }}
          >
            {TABS[tab]}
          </Button>
        ))}
      </div>
      {view === 'overview' ? (
        <AdminOverview />
      ) : view === 'health' ? (
        <AdminHealth />
      ) : view === 'logs' ? (
        <AdminLogs />
      ) : (
        <>
      {view === 'accounts' && <NewAccountForm />}
      <form
        className="mb-5 flex flex-wrap gap-2 rounded-2xl border border-slate-200 bg-white p-4 sm:flex-nowrap sm:p-5"
        role="search"
        onSubmit={(event) => {
          event.preventDefault()
          setQ(search.trim())
          setPage(1)
        }}
      >
        <label htmlFor="admin-search" className="sr-only">
          Search records
        </label>
        <input
          className={inputClass}
          id="admin-search"
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search records"
        />
        {view === 'reports' && (
          <select
            aria-label="Report status"
            className={`${inputClass} sm:w-44 sm:shrink-0`}
            value={reportStatus}
            onChange={(event) => {
              setReportStatus(event.target.value as ReportStatusFilter)
              setPage(1)
            }}
          >
            <option value="">All</option>
            <option value="open">Open</option>
            <option value="resolved">Resolved</option>
          </select>
        )}
        {view === 'runs' && (
          <select
            aria-label="Run outcome"
            className={`${inputClass} sm:w-48 sm:shrink-0`}
            value={runOutcome}
            onChange={(event) => {
              setRunOutcome(event.target.value as RunOutcomeFilter)
              setPage(1)
            }}
          >
            <option value="">All</option>
            <option value="success">Success</option>
            <option value="running">Running</option>
            <option value="timeout">Timeout</option>
            <option value="quota">Quota</option>
            <option value="invalid_output">Invalid output</option>
            <option value="unavailable">Unavailable</option>
          </select>
        )}
        <Button type="submit">Search</Button>
      </form>
      {resolve.isError && (
        <p role="alert" className="mb-4 text-red-800">
          {errorMessage(resolve.error, 'Could not update the report.')}
        </p>
      )}
      {changeStatus.isError && (
        <p role="alert" className="mb-4 text-red-800">
          {errorMessage(changeStatus.error, 'Could not change account status.')}
        </p>
      )}
      {forceSignOut.isError && (
        <p role="alert" className="mb-4 text-red-800">
          {errorMessage(forceSignOut.error, 'Could not sign out the account.')}
        </p>
      )}
      {query.isPending ? (
        <Spinner label="Loading records" />
      ) : query.isError ? (
        <div role="alert">
          <p>{errorMessage(query.error, 'Could not load records.')}</p>
          <Button onClick={() => query.refetch()}>Try again</Button>
        </div>
      ) : (
        <>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold">{TABS[view]}</h2>
            <p className="text-sm text-slate-600">{query.data.meta.total} {query.data.meta.total === 1 ? 'record' : 'records'}</p>
          </div>
          {query.data.data.length === 0 && <p className="rounded-xl border border-dashed border-slate-300 bg-white py-10 text-center text-slate-600">No matching records.</p>}
          <ul className="divide-y divide-slate-200 overflow-hidden rounded-2xl border border-slate-200 bg-white empty:hidden">
            {query.data.data.map((item) => (
              <li key={item.id} className="px-5 py-4 transition-colors hover:bg-slate-50/60">
                {'enabled' in item ? (
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="break-all font-medium">{item.email}</p>
                      <div className="mt-2 flex flex-wrap items-center gap-2">
                        <span className="text-sm capitalize text-slate-600">{item.role}</span>
                        <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${item.enabled ? 'bg-teal-100 text-teal-950' : 'bg-slate-100 text-slate-700'}`}>{item.enabled ? 'Active' : 'Disabled'}</span>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <ResetPassword id={item.id} email={item.email} />
                      {item.id !== user?.id && (
                        <Button
                          variant="secondary"
                          disabled={forceSignOut.isPending}
                          onClick={() => {
                            void handleForceSignOut(item.id, item.email)
                          }}
                        >
                          Sign out
                        </Button>
                      )}
                      <Button
                        variant="secondary"
                        disabled={changeStatus.isPending}
                        onClick={() => changeStatus.mutate({ id: item.id, enabled: !item.enabled })}
                      >
                        {item.enabled ? 'Disable' : 'Enable'}
                      </Button>
                    </div>
                  </div>
                ) : 'outcome' in item ? (
                  <>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="break-all font-medium">{item.userEmail}</p>
                      <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${item.outcome === 'success' ? 'bg-teal-100 text-teal-950' : 'bg-amber-100 text-amber-950'}`}>{item.outcome}</span>
                    </div>
                    <p className="mt-1 text-sm">
                      {item.provider
                        ? `${item.provider} · ${item.model || 'No model'}`
                        : item.providerTrace.length
                          ? item.providerTrace
                              .map((t) => `${t.provider} · ${t.model || 'no model'} (${t.outcome.replaceAll('_', ' ')}${t.reason ? `: ${t.reason}` : ''})`)
                              .reduce((text, step, i) => (i ? `${text}, then ${step}` : `Tried ${step}`), '')
                          : 'No provider was reached'}
                    </p>
                    {item.sourceLabel && <p className="mt-1 break-words text-sm text-slate-700">Part: {item.sourceLabel}</p>}
                    <p className="mt-1 text-sm text-slate-600">
                      {new Date(item.startedAt).toLocaleString()} · {item.durationMs ?? 0} ms
                    </p>
                  </>
                ) : (
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-medium capitalize">{item.reason.replaceAll('_', ' ')}</p>
                        <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${item.resolvedAt ? 'bg-teal-100 text-teal-950' : 'bg-amber-100 text-amber-950'}`}>{item.resolvedAt ? 'Resolved' : 'Open'}</span>
                      </div>
                      <p className="mt-1 break-all text-sm">{item.reporterEmail}</p>
                      <p className="mt-1 text-sm text-slate-600">
                        Question {item.position} · {item.model || 'Manually created'} ·{' '}
                        {new Date(item.createdAt).toLocaleString()}
                      </p>
                    </div>
                    <Button
                      variant="secondary"
                      disabled={resolve.isPending}
                      onClick={() => resolve.mutate({ id: item.id, resolved: !item.resolvedAt })}
                    >
                      {item.resolvedAt ? 'Reopen' : 'Mark resolved'}
                    </Button>
                  </div>
                )}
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
            <Button
              variant="secondary"
              disabled={page >= query.data.meta.total_pages}
              onClick={() => setPage(page + 1)}
            >
              Next
            </Button>
          </nav>
        </>
      )}
        </>
      )}
    </>
  )
}
