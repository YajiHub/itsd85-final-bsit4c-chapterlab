import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { ChartCard, DailyBars, ShareBars, StatTile } from '../components/AdminCharts'
import { Button } from '../components/Button'
import { Spinner } from '../components/Spinner'
import { errorMessage } from '../lib/errors'
import { inputClass } from '../lib/styles'

function seconds(ms: number | null | undefined) {
  if (ms == null) return 'none yet'
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`
}

export function AdminOverview() {
  const [days, setDays] = useState(14)
  const query = useQuery({
    queryKey: ['administration', 'overview', days],
    queryFn: async () => {
      const utc_offset = -new Date().getTimezoneOffset()
      const { data, error } = await api.GET('/api/v1/admin/overview', { params: { query: { days, utc_offset } } })
      if (error || !data) throw error || new Error('Could not load the overview.')
      return data
    },
    refetchInterval: 60_000,
  })

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">Overview</h2>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          Period
          <select className={`${inputClass} !w-auto`} value={days} onChange={(event) => setDays(Number(event.target.value))}>
            <option value={7}>Last 7 days</option>
            <option value={14}>Last 14 days</option>
          </select>
        </label>
      </div>
      {query.isPending ? (
        <Spinner label="Loading overview" />
      ) : query.isError ? (
        <div role="alert">
          <p>{errorMessage(query.error, 'Could not load the overview.')}</p>
          <Button onClick={() => query.refetch()}>Try again</Button>
        </div>
      ) : (
        <OverviewBody data={query.data} />
      )}
    </>
  )
}

type Overview = components['schemas']['AdminOverview']

function OverviewBody({ data }: { data: Overview }) {
  const { totals, generation: gen, requests: req, daily, agent, capacity } = data
  const agentState = !agent.configured ? 'Not set up' : !agent.reachable ? 'Offline' : agent.busy ? 'Busy' : 'Online'
  const dayKeys = daily.map((d) => d.day)
  const pick = (key: keyof (typeof daily)[number]) => daily.map((d) => Number(d[key]))
  const successRate = gen.runs ? Math.round((gen.succeeded / gen.runs) * 100) : null
  const problemShare = req.total ? (((req.serverErrors + req.rateLimited) / req.total) * 100).toFixed(1) : null

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
        <StatTile label="Students" value={totals.students} note={`${totals.admins} administrators · ${totals.disabled} disabled`} />
        <StatTile label="Lessons" value={totals.lessons} note={`${totals.packs} study packs`} />
        <StatTile label="Completed attempts" value={totals.attemptsCompleted} note={`${totals.reports} reported questions`} />
        <StatTile
          label="Generation success"
          value={successRate == null ? 'No runs' : `${successRate}%`}
          note={`${gen.succeeded} of ${gen.runs} runs · median ${seconds(gen.medianMs)}`}
        />
        <StatTile
          label="Generations today"
          value={`${capacity.usedToday} of ${capacity.dailyCap}`}
          note={`Each student can generate ${capacity.perStudentHourly} per hour`}
        />
        <StatTile
          label="Laptop agent"
          value={agentState}
          note={agent.configured ? agent.models.join(', ') : 'Generation uses the API providers only'}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard title="Study pack generations" note={`${gen.fallbackRuns} runs needed a fallback provider`}>
          <DailyBars
            days={dayKeys}
            unit="generation runs"
            series={[
              { key: 'ok', label: 'Succeeded', color: '1', values: pick('generationsSucceeded') },
              { key: 'failed', label: 'Failed', color: '2', values: pick('generationsFailed') },
            ]}
          />
        </ChartCard>
        <ChartCard title="Student activity">
          <DailyBars
            days={dayKeys}
            mode="grouped"
            unit="sign ups, attempts and imported sources"
            series={[
              { key: 'attempts', label: 'Attempts started', color: '1', values: pick('attempts') },
              { key: 'signups', label: 'New accounts', color: '3', values: pick('signups') },
              { key: 'sources', label: 'Sources imported', color: '2', values: pick('sourcesImported') },
            ]}
          />
        </ChartCard>
        <ChartCard title="API requests" note={`${req.total} requests · p95 ${req.p95Ms ?? 0} ms`}>
          <DailyBars days={dayKeys} unit="API requests" series={[{ key: 'requests', label: 'Requests', color: '1', values: pick('requests') }]} />
        </ChartCard>
        <ChartCard title="Errors and rate limits" note={problemShare == null ? 'No requests yet' : `${problemShare}% of requests · ${req.clientErrors} other client errors`}>
          <DailyBars
            days={dayKeys}
            unit="failed requests"
            series={[
              { key: '5xx', label: 'Server errors (5xx)', color: '2', values: pick('serverErrors') },
              { key: '429', label: 'Rate limited (429)', color: '1', values: pick('rateLimited') },
            ]}
          />
        </ChartCard>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <ChartCard title="Successful packs by provider">
          <ShareBars items={gen.providers} empty="No successful generations in this period." />
        </ChartCard>
        <ChartCard title="Failed generations by cause">
          <ShareBars items={gen.failures} color="2" empty="No failed generations in this period." />
        </ChartCard>
        <ChartCard title="Generation time" note="Successful runs">
          <dl className="grid grid-cols-2 gap-3">
            <div>
              <dt className="text-sm text-slate-600">Median</dt>
              <dd className="text-xl font-semibold tabular-nums">{seconds(gen.medianMs)}</dd>
            </div>
            <div>
              <dt className="text-sm text-slate-600">Slowest 5%</dt>
              <dd className="text-xl font-semibold tabular-nums">{seconds(gen.p95Ms)}</dd>
            </div>
          </dl>
        </ChartCard>
      </div>

      <ChartCard title="Slowest routes" note="By 95th percentile response time">
        {req.slowest.length === 0 ? (
          <p className="text-sm text-slate-600">No requests recorded in this period.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[28rem] text-left text-sm">
              <thead className="text-slate-600">
                <tr>
                  <th className="py-1.5 pr-3 font-medium">Route</th>
                  <th className="py-1.5 pr-3 text-right font-medium">Requests</th>
                  <th className="py-1.5 pr-3 text-right font-medium">Server errors</th>
                  <th className="py-1.5 text-right font-medium">p95</th>
                </tr>
              </thead>
              <tbody className="tabular-nums">
                {req.slowest.map((r) => (
                  <tr key={`${r.method} ${r.route}`} className="border-t border-slate-200">
                    <td className="break-all py-1.5 pr-3 font-mono text-xs">
                      <span className="font-semibold">{r.method}</span> {r.route}
                    </td>
                    <td className="py-1.5 pr-3 text-right">{r.count}</td>
                    <td className="py-1.5 pr-3 text-right">{r.errors}</td>
                    <td className="py-1.5 text-right">{r.p95Ms} ms</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </ChartCard>
      <p className="text-xs text-slate-500">
        Request logs keep the route, status and timing for 14 days. No lesson text, answers or provider output is stored. Updated {new Date(data.generatedAt).toLocaleTimeString()}.
      </p>
    </div>
  )
}
