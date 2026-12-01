import { useState, type FormEvent, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { ChartCard } from '../components/AdminCharts'
import { Button } from '../components/Button'
import { useConfirm } from '../components/ConfirmDialog'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import { inputClass } from '../lib/styles'
import { toast } from '../lib/toast'

type AdminHealthData = components['schemas']['AdminHealthOut']
type BackupFile = components['schemas']['BackupFileOut']
type BackupRestoreResult = components['schemas']['BackupRestoreOut']
type BackupConfigInput = components['schemas']['BackupConfigInput']

const BACKUPS_PAGE_SIZE = 8

function formatUptime(totalSeconds: number) {
  const seconds = Math.max(0, Math.floor(totalSeconds))
  const days = Math.floor(seconds / 86_400)
  const hours = Math.floor((seconds % 86_400) / 3_600)
  const minutes = Math.floor((seconds % 3_600) / 60)
  const secs = seconds % 60
  if (days > 0) return `${days}d ${hours}h ${minutes}m`
  if (hours > 0) return `${hours}h ${minutes}m`
  if (minutes > 0) return `${minutes}m ${secs}s`
  return `${secs}s`
}

function formatBytes(bytes: number | null | undefined) {
  if (bytes == null) return '—'
  if (bytes < 1024) return `${bytes} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  let value = bytes / 1024
  let unitIndex = 0
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024
    unitIndex += 1
  }
  return `${value.toFixed(value >= 10 ? 1 : 2)} ${units[unitIndex]}`
}

function HealthStatTile({
  label,
  value,
  title,
  note,
  valueClassName = '',
}: {
  label: string
  value: ReactNode
  title?: string
  note?: ReactNode
  valueClassName?: string
}) {
  return (
    <div className="min-w-0 overflow-hidden rounded-2xl border border-slate-200 bg-white p-4">
      <p className="truncate text-sm text-slate-600">{label}</p>
      <p className={`mt-1 truncate text-2xl font-semibold tabular-nums text-slate-900 ${valueClassName}`} title={title}>
        {value}
      </p>
      {note && <p className="mt-1 truncate text-xs text-slate-600">{note}</p>}
    </div>
  )
}

export function AdminHealth() {
  const queryClient = useQueryClient()
  const [confirmDialog, confirm] = useConfirm()
  const [lastRestore, setLastRestore] = useState<BackupRestoreResult | null>(null)

  const query = useQuery({
    queryKey: ['administration', 'health'],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/admin/health')
      if (error || !data) throw error || new Error('Could not load system health.')
      return data
    },
    refetchInterval: 60_000,
  })

  const backupsQuery = useQuery({
    queryKey: ['administration', 'backups'],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/admin/backups')
      if (error || !data) throw error || new Error('Could not load backups.')
      return data
    },
    refetchInterval: 60_000,
  })

  const backupMutation = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST('/api/v1/admin/backups')
      if (error || !data) throw error || new Error('Could not create backup.')
      return data
    },
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['administration', 'health'] }),
        queryClient.invalidateQueries({ queryKey: ['administration', 'backups'] }),
      ])
    },
  })

  const deleteBackup = useMutation({
    mutationFn: async (filename: string) => {
      const { error } = await api.DELETE('/api/v1/admin/backups/{filename}', {
        params: { path: { filename } },
      })
      if (error) throw error
    },
    onSuccess: async () => {
      toast({ tone: 'info', title: 'Backup deleted' })
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['administration', 'health'] }),
        queryClient.invalidateQueries({ queryKey: ['administration', 'backups'] }),
      ])
    },
  })

  const restoreBackup = useMutation({
    mutationFn: async (filename: string) => {
      const { data, error } = await api.POST('/api/v1/admin/backups/{filename}/restore', {
        params: { path: { filename } },
        body: { confirm: 'RESTORE' },
      })
      if (error || !data) throw error || new Error('Could not restore backup.')
      return data
    },
    onSuccess: async (data) => {
      setLastRestore(data)
      toast({
        tone: 'success',
        title: 'Backup restored',
        body: `Restored ${data.totalRows} rows across ${data.restoredTables} tables. Safety backup: ${data.safetyBackup}`,
      })
      await queryClient.invalidateQueries({ queryKey: ['administration'] })
    },
  })

  const saveBackupConfig = useMutation({
    mutationFn: async (body: BackupConfigInput) => {
      const { data, error } = await api.PUT('/api/v1/admin/backups/config', { body })
      if (error || !data) throw error || new Error('Could not save auto-backup schedule.')
      return data
    },
    onSuccess: async () => {
      toast({ tone: 'success', title: 'Auto-backup schedule saved' })
      await queryClient.invalidateQueries({ queryKey: ['administration', 'health'] })
    },
  })

  const handleDeleteBackup = async (filename: string) => {
    const ok = await confirm({
      title: 'Delete backup?',
      body: (
        <>
          Permanently remove <span className="font-mono text-xs">{filename}</span> from the backup directory. This cannot be undone.
        </>
      ),
      confirmLabel: 'Delete',
      tone: 'danger',
    })
    if (ok) deleteBackup.mutate(filename)
  }

  const handleRestoreBackup = async (filename: string) => {
    const ok = await confirm({
      title: 'Restore this backup?',
      body: `Replace current database contents with ${filename}? ChapterLab will automatically create a pre-restore safety backup first.`,
      confirmLabel: 'Restore backup',
      tone: 'danger',
    })
    if (ok) restoreBackup.mutate(filename)
  }

  const isRefreshing = query.isFetching || backupsQuery.isFetching

  return (
    <>
      {confirmDialog}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">System health</h2>
        <Button
          variant="secondary"
          disabled={isRefreshing}
          onClick={() => {
            void query.refetch()
            void backupsQuery.refetch()
          }}
        >
          {isRefreshing ? 'Refreshing…' : 'Refresh'}
        </Button>
      </div>
      {query.isPending ? (
        <Spinner label="Loading system health" />
      ) : query.isError ? (
        <div role="alert">
          <p>{errorMessage(query.error, 'Could not load system health.')}</p>
          <Button onClick={() => query.refetch()}>Try again</Button>
        </div>
      ) : (
        <HealthBody
          data={query.data}
          backups={backupsQuery.data ?? []}
          backupsError={backupsQuery.isError ? errorMessage(backupsQuery.error, 'Could not load backups.') : null}
          isBackingUp={backupMutation.isPending}
          backupError={backupMutation.isError ? errorMessage(backupMutation.error, 'Could not create backup.') : null}
          deleteError={deleteBackup.isError ? errorMessage(deleteBackup.error, 'Could not delete backup.') : null}
          deletingFilename={deleteBackup.isPending ? (deleteBackup.variables ?? null) : null}
          restoreError={restoreBackup.isError ? errorMessage(restoreBackup.error, 'Could not restore backup.') : null}
          restoringFilename={restoreBackup.isPending ? (restoreBackup.variables ?? null) : null}
          lastRestore={lastRestore}
          onDismissRestore={() => setLastRestore(null)}
          isSavingSchedule={saveBackupConfig.isPending}
          scheduleError={saveBackupConfig.isError ? errorMessage(saveBackupConfig.error, 'Could not save auto-backup schedule.') : null}
          onSaveSchedule={(body, onSaved) => {
            saveBackupConfig.mutate(body, { onSuccess: onSaved })
          }}
          onResetScheduleError={() => saveBackupConfig.reset()}
          onRunBackup={() => backupMutation.mutate()}
          onDeleteBackup={(filename) => {
            void handleDeleteBackup(filename)
          }}
          onRestoreBackup={(filename) => {
            void handleRestoreBackup(filename)
          }}
        />
      )}
    </>
  )
}

function HealthBody({
  data,
  backups,
  backupsError,
  isBackingUp,
  backupError,
  deleteError,
  deletingFilename,
  restoreError,
  restoringFilename,
  lastRestore,
  onDismissRestore,
  isSavingSchedule,
  scheduleError,
  onSaveSchedule,
  onResetScheduleError,
  onRunBackup,
  onDeleteBackup,
  onRestoreBackup,
}: {
  data: AdminHealthData
  backups: BackupFile[]
  backupsError: string | null
  isBackingUp: boolean
  backupError: string | null
  deleteError: string | null
  deletingFilename: string | null
  restoreError: string | null
  restoringFilename: string | null
  lastRestore: BackupRestoreResult | null
  onDismissRestore: () => void
  isSavingSchedule: boolean
  scheduleError: string | null
  onSaveSchedule: (body: BackupConfigInput, onSaved: () => void) => void
  onResetScheduleError: () => void
  onRunBackup: () => void
  onDeleteBackup: (filename: string) => void
  onRestoreBackup: (filename: string) => void
}) {
  const { server, backup, agent, providers } = data
  const backupConfigured = backup.status === 'configured'
  const backupBusy = isBackingUp || deletingFilename !== null || restoringFilename !== null
  const agentState = !agent.configured ? 'Not configured' : !agent.reachable ? 'Offline' : agent.busy ? 'Busy' : 'Online'
  const isLongVersion = server.version.length > 12
  const displayVersion = isLongVersion ? server.version.slice(0, 7) : server.version
  const uptime = formatUptime(server.uptimeSeconds)

  const [showScheduleForm, setShowScheduleForm] = useState(false)
  const [autoEnabled, setAutoEnabled] = useState(backup.autoEnabled)
  const [intervalHours, setIntervalHours] = useState(String(backup.intervalHours))
  const [retentionCount, setRetentionCount] = useState(String(backup.retentionCount))
  const [scheduleValidationError, setScheduleValidationError] = useState<string | null>(null)

  const [page, setPage] = useState(1)
  const totalPages = Math.max(1, Math.ceil(backups.length / BACKUPS_PAGE_SIZE))
  const currentPage = Math.min(page, totalPages)
  const visibleBackups = backups.slice((currentPage - 1) * BACKUPS_PAGE_SIZE, currentPage * BACKUPS_PAGE_SIZE)

  const handleToggleSchedule = () => {
    if (!showScheduleForm) {
      setAutoEnabled(backup.autoEnabled)
      setIntervalHours(String(backup.intervalHours))
      setRetentionCount(String(backup.retentionCount))
      setScheduleValidationError(null)
      onResetScheduleError()
    }
    setShowScheduleForm((prev) => !prev)
  }

  const handleScheduleSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const parsedInterval = Number(intervalHours)
    const parsedRetention = Number(retentionCount)
    if (!Number.isInteger(parsedInterval) || parsedInterval < 1 || parsedInterval > 168) {
      setScheduleValidationError('Interval (hours) must be a whole number between 1 and 168.')
      return
    }
    if (!Number.isInteger(parsedRetention) || parsedRetention < 1 || parsedRetention > 100) {
      setScheduleValidationError('Keep last backups must be a whole number between 1 and 100.')
      return
    }
    setScheduleValidationError(null)
    onSaveSchedule(
      {
        autoEnabled,
        intervalHours: parsedInterval,
        retentionCount: parsedRetention,
      },
      () => setShowScheduleForm(false),
    )
  }

  const activeScheduleError = scheduleValidationError ?? scheduleError

  return (
    <div className="space-y-5">
      <ChartCard title="Server & database">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          <HealthStatTile
            label="Version"
            value={displayVersion}
            title={server.version}
            valueClassName={isLongVersion ? 'font-mono' : ''}
          />
          <HealthStatTile label="Python" value={server.pythonVersion} title={server.pythonVersion} />
          <HealthStatTile label="Uptime" value={uptime} title={uptime} />
          <HealthStatTile
            label="Database"
            value={
              <span className={`inline-block rounded-full px-2.5 py-0.5 text-sm font-semibold ${server.databaseOk ? 'bg-teal-100 text-teal-950' : 'bg-red-100 text-red-900'}`}>
                {server.databaseOk ? 'OK' : 'Error'}
              </span>
            }
            note={`${server.databaseLatencyMs} ms latency`}
          />
          <HealthStatTile label="Provider mode" value={server.providerMode} title={server.providerMode} />
        </div>
      </ChartCard>

      <ChartCard title="Backup status">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${backupConfigured ? 'bg-teal-100 text-teal-950' : 'bg-slate-100 text-slate-700'}`}>
              {backupConfigured ? 'Configured' : 'Not configured'}
            </span>
            {backup.autoEnabled && (
              <span className="rounded-full bg-sky-100 px-2.5 py-1 text-xs font-semibold text-sky-950">
                Auto-backup: every {backup.intervalHours}h (keeps {backup.retentionCount})
              </span>
            )}
            {!backupConfigured && <p className="text-sm text-slate-600">No backup directory configured.</p>}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {backupConfigured && (
              <Button variant="secondary" aria-expanded={showScheduleForm} onClick={handleToggleSchedule}>
                Configure schedule
              </Button>
            )}
            <Button variant="secondary" disabled={!backupConfigured || isBackingUp || restoringFilename !== null} onClick={onRunBackup}>
              {isBackingUp ? 'Backing up…' : 'Run backup now'}
            </Button>
          </div>
        </div>

        {backupConfigured && showScheduleForm && (
          <form onSubmit={handleScheduleSubmit} className="mb-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="flex flex-col gap-4">
              <label className="inline-flex cursor-pointer items-center gap-2.5 text-sm font-medium text-slate-900">
                <input
                  type="checkbox"
                  checked={autoEnabled}
                  onChange={(e) => setAutoEnabled(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-teal-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
                />
                Enable automatic backups
              </label>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="backup-interval-hours" className="mb-1 block text-sm font-medium text-slate-700">
                    Interval (hours)
                  </label>
                  <input
                    id="backup-interval-hours"
                    type="number"
                    min={1}
                    max={168}
                    step={1}
                    required
                    value={intervalHours}
                    onChange={(e) => setIntervalHours(e.target.value)}
                    className={inputClass}
                  />
                </div>
                <div>
                  <label htmlFor="backup-retention-count" className="mb-1 block text-sm font-medium text-slate-700">
                    Keep last backups
                  </label>
                  <input
                    id="backup-retention-count"
                    type="number"
                    min={1}
                    max={100}
                    step={1}
                    required
                    value={retentionCount}
                    onChange={(e) => setRetentionCount(e.target.value)}
                    className={inputClass}
                  />
                </div>
              </div>
              {activeScheduleError && (
                <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900">
                  {activeScheduleError}
                </div>
              )}
              <div className="flex flex-wrap items-center gap-2">
                <Button type="submit" disabled={isSavingSchedule}>
                  {isSavingSchedule ? 'Saving…' : 'Save schedule'}
                </Button>
                <Button variant="ghost" disabled={isSavingSchedule} onClick={() => setShowScheduleForm(false)}>
                  Cancel
                </Button>
              </div>
            </div>
          </form>
        )}

        {lastRestore && (
          <div role="status" className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-950">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0 space-y-1">
                <p className="font-semibold text-emerald-950">Restore complete</p>
                <p>
                  Restored from: <span className="break-all font-mono text-xs">{lastRestore.filename}</span>
                </p>
                <p>
                  Restored {lastRestore.totalRows} rows across {lastRestore.restoredTables} tables
                </p>
                <p>
                  Pre-restore safety backup: <span className="break-all font-mono text-xs">{lastRestore.safetyBackup}</span>
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <a
                  href={`/api/v1/admin/backups/${encodeURIComponent(lastRestore.safetyBackup)}`}
                  download={lastRestore.safetyBackup}
                  className="font-medium text-emerald-900 underline underline-offset-2 hover:text-emerald-950"
                >
                  Download safety backup
                </a>
                <Button variant="secondary" className="!min-h-8 px-2.5 py-1 text-xs" onClick={onDismissRestore}>
                  Dismiss
                </Button>
              </div>
            </div>
          </div>
        )}

        {backupError && (
          <div role="alert" className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900">
            {backupError}
          </div>
        )}

        {backupConfigured && (
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="min-w-0">
              <dt className="text-sm text-slate-600">Latest backup</dt>
              <dd className="mt-1 break-all font-mono text-sm text-slate-900">{backup.latestFile || 'None yet'}</dd>
            </div>
            <div className="min-w-0">
              <dt className="text-sm text-slate-600">Timestamp</dt>
              <dd className="mt-1 text-sm text-slate-900">{backup.latestAt ? new Date(backup.latestAt).toLocaleString() : '—'}</dd>
            </div>
            <div className="min-w-0">
              <dt className="text-sm text-slate-600">File size</dt>
              <dd className="mt-1 text-sm tabular-nums text-slate-900">{formatBytes(backup.sizeBytes)}</dd>
            </div>
            <div className="min-w-0">
              <dt className="text-sm text-slate-600">Total backup files</dt>
              <dd className="mt-1 text-sm tabular-nums text-slate-900">{backup.fileCount}</dd>
            </div>
          </dl>
        )}

        {backupsError && <p className="mt-4 text-sm text-red-700">{backupsError}</p>}
        {deleteError && (
          <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900">
            {deleteError}
          </div>
        )}
        {restoreError && (
          <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900">
            {restoreError}
          </div>
        )}

        {backups.length > 0 && (
          <div className="mt-5 border-t border-slate-200 pt-4">
            <h4 className="mb-2 text-sm font-medium text-slate-900">Recent backups</h4>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[32rem] text-left text-sm">
                <thead className="text-slate-600">
                  <tr>
                    <th className="py-1.5 pr-3 font-medium">File</th>
                    <th className="py-1.5 pr-3 font-medium">Created</th>
                    <th className="py-1.5 pr-3 text-right font-medium">Size</th>
                    <th className="py-1.5 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody className="tabular-nums">
                  {visibleBackups.map((b) => (
                    <tr key={b.filename} className="border-t border-slate-200">
                      <td className="break-all py-2 pr-3 font-mono text-xs text-slate-900">{b.filename}</td>
                      <td className="py-2 pr-3 text-slate-700">{new Date(b.createdAt).toLocaleString()}</td>
                      <td className="py-2 pr-3 text-right text-slate-700">{formatBytes(b.sizeBytes)}</td>
                      <td className="py-2 text-right">
                        <div className="inline-flex items-center justify-end gap-3">
                          <a
                            href={`/api/v1/admin/backups/${encodeURIComponent(b.filename)}`}
                            download={b.filename}
                            className="font-medium text-teal-800 underline-offset-2 hover:underline"
                          >
                            Download
                          </a>
                          {b.filename.endsWith('.json.gz') && (
                            <Button
                              variant="secondary"
                              className="!min-h-8 px-2.5 py-1 text-xs"
                              disabled={backupBusy}
                              onClick={() => onRestoreBackup(b.filename)}
                            >
                              {restoringFilename === b.filename ? 'Restoring…' : 'Restore'}
                            </Button>
                          )}
                          <Button
                            variant="danger"
                            className="!min-h-8 px-2.5 py-1 text-xs"
                            disabled={deletingFilename === b.filename || restoringFilename !== null}
                            onClick={() => onDeleteBackup(b.filename)}
                          >
                            {deletingFilename === b.filename ? 'Deleting…' : 'Delete'}
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {backups.length > BACKUPS_PAGE_SIZE && (
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-3">
                <Button
                  variant="secondary"
                  className="!min-h-8 px-3 py-1 text-xs"
                  disabled={currentPage <= 1}
                  onClick={() => setPage(Math.max(1, currentPage - 1))}
                >
                  Previous
                </Button>
                <span className="text-xs tabular-nums text-slate-600">
                  Page {currentPage} of {totalPages} ({backups.length} total)
                </span>
                <Button
                  variant="secondary"
                  className="!min-h-8 px-3 py-1 text-xs"
                  disabled={currentPage >= totalPages}
                  onClick={() => setPage(Math.min(totalPages, currentPage + 1))}
                >
                  Next
                </Button>
              </div>
            )}
          </div>
        )}
      </ChartCard>

      <ChartCard title="AI providers (last 24 hours)">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <span className="font-medium text-slate-900">Laptop agent</span>
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                !agent.configured
                  ? 'bg-slate-200 text-slate-700'
                  : !agent.reachable
                    ? 'bg-red-100 text-red-900'
                    : agent.busy
                      ? 'bg-amber-100 text-amber-950'
                      : 'bg-teal-100 text-teal-950'
              }`}
            >
              {agentState}
            </span>
          </div>
          <p className="min-w-0 break-words text-xs text-slate-600">
            Configured: {agent.configured ? 'Yes' : 'No'} · Reachable: {agent.reachable ? 'Yes' : 'No'} · Busy: {agent.busy ? 'Yes' : 'No'}
            {agent.models.length > 0 ? ` · Models: ${agent.models.join(', ')}` : ''}
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[38rem] text-left text-sm">
            <thead className="text-slate-600">
              <tr>
                <th className="py-1.5 pr-3 font-medium">Provider</th>
                <th className="py-1.5 pr-3 font-medium">Model</th>
                <th className="py-1.5 pr-3 font-medium">Status</th>
                <th className="py-1.5 pr-3 text-right font-medium">24h runs</th>
                <th className="py-1.5 pr-3 text-right font-medium">Succeeded</th>
                <th className="py-1.5 pr-3 text-right font-medium">Failed</th>
                <th className="py-1.5 pr-3 text-right font-medium">Success rate</th>
                <th className="py-1.5 text-right font-medium">Median latency</th>
              </tr>
            </thead>
            <tbody className="tabular-nums">
              {providers.map((item) => (
                <tr key={item.provider} className="border-t border-slate-200">
                  <td className="py-2 pr-3 font-medium text-slate-900">{item.provider}</td>
                  <td className="max-w-[18rem] break-words py-2 pr-3 font-mono text-xs text-slate-700">{item.model || '—'}</td>
                  <td className="py-2 pr-3">
                    <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${item.configured ? 'bg-teal-100 text-teal-950' : 'bg-slate-100 text-slate-700'}`}>
                      {item.configured ? 'Configured' : 'Not configured'}
                    </span>
                  </td>
                  <td className="py-2 pr-3 text-right">{item.runs24H}</td>
                  <td className="py-2 pr-3 text-right">{item.succeeded24H}</td>
                  <td className="py-2 pr-3 text-right">{item.failed24H}</td>
                  <td className="py-2 pr-3 text-right">{item.successRatePct != null ? `${item.successRatePct}%` : '—'}</td>
                  <td className="py-2 text-right">{item.medianMs != null ? `${item.medianMs} ms` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </ChartCard>

      <p className="text-xs text-slate-500">Updated {new Date(data.generatedAt).toLocaleTimeString()}.</p>
    </div>
  )
}
