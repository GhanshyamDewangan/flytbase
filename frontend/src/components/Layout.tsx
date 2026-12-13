import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Clock,
  Film,
  LayoutDashboard,
  Radio,
  Settings,
  Shield,
} from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'
import { api } from '../services/api'
import { FloatingAssistant } from './FloatingAssistant'
import { StatusBadge } from './ui'

const navSections = [
  {
    heading: 'Monitor',
    items: [
      { to: '/', label: 'Overview', icon: LayoutDashboard },
      { to: '/live', label: 'Live & CCTV', icon: Radio },
    ],
  },
  {
    heading: 'Investigate',
    items: [
      { to: '/frames', label: 'Frame Explorer', icon: Film },
      { to: '/events', label: 'Events', icon: Activity },
      { to: '/timeline', label: 'Timeline', icon: Clock },
      { to: '/alerts', label: 'Alerts', icon: AlertTriangle },
    ],
  },
  {
    heading: 'System',
    items: [
      { to: '/analytics', label: 'Analytics', icon: BarChart3 },
      { to: '/settings', label: 'Settings', icon: Settings },
    ],
  },
]

export function Layout() {
  const { data: simStatus } = useQuery({
    queryKey: ['simulation-status'],
    queryFn: api.getSimulationStatus,
    refetchInterval: 2000,
  })
  const { data: overview } = useQuery({
    queryKey: ['overview'],
    queryFn: api.getOverview,
    refetchInterval: 3000,
  })

  return (
    <div className="h-screen overflow-hidden flex bg-slate-50 text-slate-900">
      <aside className="w-60 h-full bg-slate-900 text-slate-100 flex flex-col shrink-0 border-r border-slate-800">
        <div className="px-5 py-4 border-b border-slate-800 flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-sky-600 flex items-center justify-center shrink-0">
            <Shield className="w-4 h-4 text-white" />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-semibold tracking-tight truncate">Drone Security</p>
            <p className="text-[11px] text-slate-400 truncate">FlytBase Analyst</p>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-5 overflow-y-auto">
          {navSections.map((section) => (
            <div key={section.heading}>
              <p className="px-3 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                {section.heading}
              </p>
              <div className="space-y-0.5">
                {section.items.map((item) => {
                  const Icon = item.icon
                  const showAlertBadge = item.to === '/alerts' && (overview?.active_alerts ?? 0) > 0
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === '/'}
                      className={({ isActive }) =>
                        `flex items-center justify-between gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                          isActive
                            ? 'bg-slate-800 text-white'
                            : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60'
                        }`
                      }
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <Icon className="w-4 h-4 shrink-0" />
                        <span className="truncate">{item.label}</span>
                      </div>
                      {showAlertBadge && (
                        <span className="px-1.5 py-0.5 text-[10px] font-semibold rounded-full bg-red-600 text-white">
                          {overview?.active_alerts}
                        </span>
                      )}
                    </NavLink>
                  )
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-800 bg-slate-950/40">
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-400">Simulator</span>
            <StatusBadge status={simStatus?.status ?? 'idle'} />
          </div>
          {simStatus && simStatus.total_frames > 0 && (
            <div className="mt-2">
              <div className="flex justify-between text-[11px] text-slate-400 mb-1">
                <span>Progress</span>
                <span>
                  {simStatus.current_frame_index}/{simStatus.total_frames}
                </span>
              </div>
              <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-sky-500 transition-all"
                  style={{
                    width: `${Math.round((simStatus.current_frame_index / simStatus.total_frames) * 100)}%`,
                  }}
                />
              </div>
            </div>
          )}
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-12 bg-white border-b border-slate-200 px-6 flex items-center justify-between shrink-0 text-xs text-slate-500">
          <div className="flex items-center gap-3">
            <span className="font-semibold text-slate-800">DRONE-FLYT-01</span>
            <span>|</span>
            <span>{simStatus?.current_zone ?? 'Main Dock'}</span>
          </div>
          <div className="flex items-center gap-4">
            <span>Frames: <strong className="text-slate-800">{overview?.total_frames ?? 0}</strong></span>
            <span>Alerts: <strong className="text-red-600">{overview?.active_alerts ?? 0}</strong></span>
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto">
          <div className="max-w-7xl mx-auto">
            <Outlet />
          </div>
        </main>
      </div>
      <FloatingAssistant />
    </div>
  )
}
