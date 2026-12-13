import { useQueryClient } from '@tanstack/react-query'
import { Loader2, Power, Shield } from 'lucide-react'
import { type ReactNode, useCallback, useEffect, useState } from 'react'
import { checkBackendReady } from '../services/api'

export function BackendWakeGate({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const [status, setStatus] = useState<'checking' | 'ready' | 'sleeping' | 'waking'>('checking')
  const [elapsedSec, setElapsedSec] = useState(0)

  const probe = useCallback(
    async (fromWakeClick = false) => {
      if (fromWakeClick) {
        setStatus('waking')
      }
      const ok = await checkBackendReady(5000)
      if (ok) {
        setStatus('ready')
        setElapsedSec(0)
        qc.invalidateQueries()
      } else {
        setStatus((prev) => (prev === 'waking' || fromWakeClick ? 'waking' : 'sleeping'))
      }
    },
    [qc],
  )

  useEffect(() => {
    void probe(false)
  }, [probe])

  // Auto-poll every 3s while waking up from sleep, and monitor every 20s when ready
  useEffect(() => {
    if (status === 'waking') {
      const poll = window.setInterval(() => {
        void probe(true)
      }, 3000)
      const timer = window.setInterval(() => {
        setElapsedSec((s) => s + 1)
      }, 1000)
      return () => {
        window.clearInterval(poll)
        window.clearInterval(timer)
      }
    }
    if (status === 'ready') {
      let consecutiveFailures = 0
      const healthWatch = window.setInterval(async () => {
        if (qc.isMutating() > 0) {
          consecutiveFailures = 0
          return
        }
        const ok = await checkBackendReady(10000)
        if (ok) {
          consecutiveFailures = 0
        } else {
          consecutiveFailures += 1
          if (consecutiveFailures >= 3) {
            setStatus('sleeping')
          }
        }
      }, 30000)
      return () => window.clearInterval(healthWatch)
    }
  }, [status, probe, qc])

  if (status === 'ready') {
    return <>{children}</>
  }

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
      <div className="max-w-md w-full bg-white border border-slate-200 rounded-2xl shadow-sm p-7 text-center space-y-5">
        <div className="w-12 h-12 rounded-xl bg-slate-900 text-white flex items-center justify-center mx-auto">
          <Shield className="w-6 h-6" />
        </div>

        <div>
          <h1 className="text-lg font-semibold text-slate-900">Drone Security Analyst</h1>
          {status === 'checking' && (
            <p className="text-sm text-slate-500 mt-1.5">Connecting to backend server...</p>
          )}
          {status === 'sleeping' && (
            <p className="text-sm text-slate-600 mt-1.5">
              Backend server is currently in sleep mode due to inactivity. Click below to wake it up.
            </p>
          )}
          {status === 'waking' && (
            <div className="mt-2 space-y-1.5">
              <p className="text-sm font-medium text-sky-700">
                Waking up server from sleep... ({elapsedSec}s)
              </p>
              <p className="text-xs text-slate-500">
                This usually takes 30–50 seconds on free hosting. The dashboard will open automatically once ready.
              </p>
            </div>
          )}
        </div>

        {status === 'checking' && (
          <div className="flex justify-center py-2">
            <Loader2 className="w-6 h-6 text-slate-700 animate-spin" />
          </div>
        )}

        {status === 'sleeping' && (
          <button
            type="button"
            onClick={() => {
              setElapsedSec(0)
              void probe(true)
            }}
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 transition-colors"
          >
            <Power className="w-4 h-4" /> Wake Up Server
          </button>
        )}

        {status === 'waking' && (
          <div className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-sky-50 border border-sky-200 text-sky-800 text-sm font-medium">
            <Loader2 className="w-4 h-4 animate-spin" /> Starting Backend Services...
          </div>
        )}
      </div>
    </div>
  )
}
