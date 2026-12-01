import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { ChartCard, StatTile } from '../components/AdminCharts'
import { Button } from '../components/Button'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'

type AdminHealthData = components['schemas']['AdminHealthOut']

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

export function AdminHealth() {
  const query = useQuery({
    queryKey: ['administration', 'health'],
    queryFn: async () => {
      const { data, error } = await api.GET('/api/v1/admin/health')
      if (error || !data) throw error || new Error('Could not load system health.')
      return data
    },
    refetchInterval: 60_000,
  })

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">System health</h2>
        <Button variant="secondary" disabled={query.isFetching} onClick={() => query.refetch()}>
          {query.isFetching ? 'Refreshing…' : 'Refresh'}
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
        <HealthBody data={query.data} />
      )}
    </>
  )
}

function HealthBody({ data }: { data: AdminHealthData }) {
  const { server, backup, agent, providers } = data
  const backupConfigured = backup.status === 'configured'
  const agentState = !agent.configured ? 'Not configured' : !agent.reachable ? 'Offline' : agent.busy ? 'Busy' : 'Online'

  return (
    <div className="space-y-5">
      <ChartCard title="Server & database">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          <StatTile label="Version" value={server.version} />
          <StatTile label="Python" value={server.pythonVersion} />
          <StatTile label="Uptime" value={formatUptime(server.uptimeSeconds)} />
          <StatTile
            label="Database"
            value={
              <span className={`inline-block rounded-full px-2.5 py-0.5 text-sm font-semibold ${server.databaseOk ? 'bg-teal-100 text-teal-950' : 'bg-red-100 text-red-900'}`}>
                {server.databaseOk ? 'OK' : 'Error'}
              </span>
            }
            note={`${server.databaseLatencyMs} ms latency`}
          />
          <StatTile label="Provider mode" value={server.providerMode} />
        </div>
      </ChartCard>

      <ChartCard title="Backup status">
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${backupConfigured ? 'bg-teal-100 text-teal-950' : 'bg-slate-100 text-slate-700'}`}>
            {backupConfigured ? 'Configured' : 'Not configured'}
          </span>
          {!backupConfigured && <p className="text-sm text-slate-600">No backup directory configured.</p>}
        </div>
        {backupConfigured && (
          <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <dt className="text-sm text-slate-600">Latest backup</dt>
              <dd className="mt-1 break-all font-mono text-sm text-slate-900">{backup.latestFile || 'None yet'}</dd>
            </div>
            <div>
              <dt className="text-sm text-slate-600">Timestamp</dt>
              <dd className="mt-1 text-sm text-slate-900">{backup.latestAt ? new Date(backup.latestAt).toLocaleString() : '—'}</dd>
            </div>
            <div>
              <dt className="text-sm text-slate-600">File size</dt>
              <dd className="mt-1 text-sm tabular-nums text-slate-900">{formatBytes(backup.sizeBytes)}</dd>
            </div>
            <div>
              <dt className="text-sm text-slate-600">Total backup files</dt>
              <dd className="mt-1 text-sm tabular-nums text-slate-900">{backup.fileCount}</dd>
            </div>
          </dl>
        )}
      </ChartCard>

      <ChartCard title="AI providers (last 24 hours)">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm">
          <div className="flex flex-wrap items-center gap-2">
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
          <p className="text-xs text-slate-600">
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
                  <td className="py-2 pr-3 font-mono text-xs text-slate-700">{item.model || '—'}</td>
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
