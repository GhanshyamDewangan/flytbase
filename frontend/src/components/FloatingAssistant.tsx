import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bot, GripHorizontal, Send, User, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../services/api'

const QUICK_PROMPTS = [
  'What happened today?',
  'How many vehicles entered?',
  'Which alerts are unresolved?',
  'What happened at Warehouse?',
]

export function FloatingAssistant() {
  const qc = useQueryClient()
  const [isOpen, setIsOpen] = useState(false)
  const [input, setInput] = useState('')
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  // Position state (left, top) in viewport coordinates
  const [pos, setPos] = useState<{ x: number; y: number }>(() => ({
    x: typeof window !== 'undefined' ? Math.max(16, window.innerWidth - 404) : 800,
    y: typeof window !== 'undefined' ? Math.max(16, window.innerHeight - 544) : 160,
  }))
  const [btnPos, setBtnPos] = useState<{ x: number; y: number }>(() => ({
    x: typeof window !== 'undefined' ? Math.max(16, window.innerWidth - 180) : 900,
    y: typeof window !== 'undefined' ? Math.max(16, window.innerHeight - 68) : 600,
  }))

  const dragRef = useRef<{
    dragging: boolean
    moved: boolean
    startX: number
    startY: number
    origX: number
    origY: number
    mode: 'panel' | 'button'
  } | null>(null)

  const messagesEndRef = useRef<HTMLDivElement | null>(null)

  const { data: history } = useQuery({
    queryKey: ['assistant-history'],
    queryFn: () => api.getAssistantHistory('default'),
    enabled: isOpen,
  })

  useEffect(() => {
    if (isOpen) {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }
  }, [history, isOpen])

  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      const d = dragRef.current
      if (!d || !d.dragging) return
      const dx = e.clientX - d.startX
      const dy = e.clientY - d.startY
      if (Math.abs(dx) > 3 || Math.abs(dy) > 3) d.moved = true

      if (d.mode === 'panel') {
        const maxX = Math.max(12, window.innerWidth - 392)
        const maxY = Math.max(12, window.innerHeight - 532)
        setPos({
          x: Math.min(maxX, Math.max(12, d.origX + dx)),
          y: Math.min(maxY, Math.max(12, d.origY + dy)),
        })
      } else {
        const maxX = Math.max(12, window.innerWidth - 168)
        const maxY = Math.max(12, window.innerHeight - 52)
        setBtnPos({
          x: Math.min(maxX, Math.max(12, d.origX + dx)),
          y: Math.min(maxY, Math.max(12, d.origY + dy)),
        })
      }
    }

    const onUp = () => {
      if (dragRef.current) {
        dragRef.current.dragging = false
      }
    }

    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [])

  const chatMut = useMutation({
    mutationFn: (q: string) => api.chatAssistant(q, 'default'),
    onSuccess: () => {
      setInput('')
      setErrorMsg(null)
      qc.invalidateQueries({ queryKey: ['assistant-history'] })
    },
    onError: (err: Error) => setErrorMsg(err.message),
  })

  const submit = (q: string) => {
    const trimmed = q.trim()
    if (!trimmed || chatMut.isPending) return
    chatMut.mutate(trimmed)
  }

  if (!isOpen) {
    return (
      <button
        type="button"
        style={{ left: `${btnPos.x}px`, top: `${btnPos.y}px` }}
        onMouseDown={(e) => {
          dragRef.current = {
            dragging: true,
            moved: false,
            startX: e.clientX,
            startY: e.clientY,
            origX: btnPos.x,
            origY: btnPos.y,
            mode: 'button',
          }
        }}
        onClick={() => {
          if (!dragRef.current?.moved) setIsOpen(true)
        }}
        className="fixed z-50 inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-slate-900 text-white text-xs font-semibold shadow-lg hover:bg-slate-800 border border-slate-700 cursor-grab active:cursor-grabbing select-none"
      >
        <Bot className="w-4 h-4 text-sky-400" />
        <span>AI Assistant</span>
      </button>
    )
  }

  return (
    <div
      style={{ left: `${pos.x}px`, top: `${pos.y}px` }}
      className="fixed z-50 w-[380px] h-[520px] bg-white border border-slate-200 rounded-2xl shadow-2xl flex flex-col overflow-hidden"
    >
      <div
        onMouseDown={(e) => {
          dragRef.current = {
            dragging: true,
            moved: false,
            startX: e.clientX,
            startY: e.clientY,
            origX: pos.x,
            origY: pos.y,
            mode: 'panel',
          }
        }}
        className="px-4 py-3 bg-slate-900 text-white flex items-center justify-between cursor-grab active:cursor-grabbing select-none shrink-0"
      >
        <div className="flex items-center gap-2">
          <GripHorizontal className="w-4 h-4 text-slate-400" />
          <Bot className="w-4 h-4 text-sky-400" />
          <span className="text-sm font-semibold">AI Security Assistant</span>
        </div>
        <button
          type="button"
          onClick={() => setIsOpen(false)}
          className="p-1 rounded-md text-slate-400 hover:text-white hover:bg-slate-800"
          aria-label="Close assistant"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="px-3 py-2 border-b border-slate-100 bg-slate-50 flex flex-wrap gap-1.5 shrink-0">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => submit(q)}
            className="text-[11px] px-2 py-1 rounded-md bg-white border border-slate-200 text-slate-700 hover:bg-sky-50 hover:border-sky-200 transition-colors"
          >
            {q}
          </button>
        ))}
      </div>

      <div className="flex-1 p-3.5 overflow-y-auto space-y-3">
        {(!history || history.length === 0) && (
          <p className="text-xs text-slate-500 text-center py-8">
            Ask about frames, vehicles, alerts, or zones.
          </p>
        )}
        {(history ?? []).map((m) => (
          <div
            key={m.id}
            className={`flex gap-2 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            {m.role === 'assistant' && (
              <div className="w-6 h-6 rounded-md bg-slate-900 text-white flex items-center justify-center shrink-0 mt-0.5">
                <Bot className="w-3.5 h-3.5" />
              </div>
            )}
            <div
              className={`max-w-[82%] rounded-xl px-3 py-2 text-xs whitespace-pre-wrap leading-relaxed ${
                m.role === 'user'
                  ? 'bg-slate-900 text-white'
                  : 'bg-slate-100 text-slate-800 border border-slate-200'
              }`}
            >
              <p>{m.content}</p>
              {m.role === 'assistant' && m.supporting_frame_ids.length > 0 && (
                <div className="mt-1.5 pt-1.5 border-t border-slate-200 flex flex-wrap items-center gap-1 text-[10px]">
                  <span className="text-slate-500">Frames:</span>
                  {m.supporting_frame_ids.map((fid) => (
                    <Link
                      key={fid}
                      to={`/frames?frame=${encodeURIComponent(fid)}`}
                      className="font-mono px-1.5 py-0.5 rounded bg-white border border-slate-200 text-sky-700 hover:bg-sky-50"
                    >
                      {fid}
                    </Link>
                  ))}
                </div>
              )}
            </div>
            {m.role === 'user' && (
              <div className="w-6 h-6 rounded-md bg-sky-600 text-white flex items-center justify-center shrink-0 mt-0.5">
                <User className="w-3.5 h-3.5" />
              </div>
            )}
          </div>
        ))}
        {chatMut.isPending && (
          <p className="text-[11px] text-slate-400 italic">Querying database...</p>
        )}
        <div ref={messagesEndRef} />
      </div>

      {errorMsg && (
        <div className="mx-3 mb-2 px-2.5 py-1.5 rounded bg-red-50 border border-red-200 text-[11px] text-red-700">
          {errorMsg}
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault()
          submit(input)
        }}
        className="p-3 border-t border-slate-200 flex gap-2 shrink-0 bg-white"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask anything..."
          className="flex-1 px-3 py-1.5 text-xs border border-slate-300 rounded-lg focus:outline-none focus:border-slate-500"
        />
        <button
          type="submit"
          disabled={chatMut.isPending || !input.trim()}
          className="inline-flex items-center justify-center px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800 disabled:opacity-50"
        >
          <Send className="w-3.5 h-3.5" />
        </button>
      </form>
    </div>
  )
}
