import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Card, CardHeader, SeverityBadge, StatusBadge, formatUtc } from '../components/ui'
import { api } from '../services/api'

export function SettingsPage() {
  const qc = useQueryClient()
  const { data: rules } = useQuery({ queryKey: ['alert-rules'], queryFn: api.listRules })
  const { data: sessions } = useQuery({ queryKey: ['sim-sessions'], queryFn: api.getSimulationSessions })

  const toggleRule = useMutation({
    mutationFn: ({ ruleId, enabled }: { ruleId: string; enabled: boolean }) =>
      api.updateRule(ruleId, { enabled }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['alert-rules'] }),
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Settings & Rules</h1>
        <p className="text-sm text-slate-500">Manage security alert rules and view simulation runs.</p>
      </div>

      <Card>
        <CardHeader title="Security Alert Rules" subtitle="Enable or disable rule evaluation" />
        <div className="divide-y divide-slate-100">
          {(rules ?? []).map((r) => (
            <div key={r.rule_id} className="p-5 flex items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs text-slate-500">{r.rule_id}</span>
                  <SeverityBadge severity={r.severity} />
                </div>
                <p className="text-sm font-semibold text-slate-900 mt-1">{r.name}</p>
                <p className="text-xs text-slate-600 mt-0.5">{r.description}</p>
                <p className="text-[11px] font-mono text-slate-500 mt-1.5">
                  Parameters: {JSON.stringify(r.parameters)}
                </p>
              </div>
              <button
                onClick={() => toggleRule.mutate({ ruleId: r.rule_id, enabled: !r.enabled })}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                  r.enabled
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100'
                    : 'bg-slate-100 text-slate-600 border-slate-200 hover:bg-slate-200'
                }`}
              >
                {r.enabled ? 'Enabled' : 'Disabled'}
              </button>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <CardHeader title="Simulation Session History" subtitle="Recent backend simulation runs" />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs text-slate-500 uppercase border-b border-slate-200">
              <tr>
                <th className="px-5 py-3">Session ID</th>
                <th className="px-5 py-3">Scenario</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Progress</th>
                <th className="px-5 py-3">Started</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(sessions ?? []).map((s) => (
                <tr key={s.id}>
                  <td className="px-5 py-3 font-mono text-xs">{s.id}</td>
                  <td className="px-5 py-3 text-xs">{s.scenario_name}</td>
                  <td className="px-5 py-3">
                    <StatusBadge status={s.status} />
                  </td>
                  <td className="px-5 py-3 text-xs">
                    {s.current_frame_index} / {s.total_frames}
                  </td>
                  <td className="px-5 py-3 text-xs text-slate-500">{formatUtc(s.started_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
