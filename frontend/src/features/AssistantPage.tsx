import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bot, Send, User } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Card, CardHeader } from '../components/ui'
import { api } from '../services/api'

const SUGGESTIONS = [
  'What happened today?',
  'How many vehicles entered the property?',
  'Show all blue truck events.',
  'Which alerts are still unresolved?',
  'What happened near the Main Gate at midnight?',
  'How many people were detected near the Warehouse?',
]

export function AssistantPage() {
  const qc = useQueryClient()
  const [input, setInput] = useState('')
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const { data: history } = useQuery({
    queryKey: ['assistant-history'],
    queryFn: () => api.getAssistantHistory('default'),
  })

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

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">AI Assistant</h1>
        <p className="text-sm text-slate-500">Ask questions backed by stored surveillance records.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <Card className="lg:col-span-3 flex flex-col h-[620px]">
          <CardHeader title="Analyst Conversation" subtitle="Evidence-backed Q&A (no fabricated records)" />
          <div className="flex-1 p-5 overflow-y-auto space-y-4">
            {(!history || history.length === 0) && (
              <div className="text-sm text-slate-500 py-8 text-center">
                Ask a question about surveillance frames, vehicles, alerts, or daily activity.
              </div>
            )}
            {(history ?? []).map((m) => (
              <div
                key={m.id}
                className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                {m.role === 'assistant' && (
                  <div className="w-8 h-8 rounded-lg bg-slate-900 text-white flex items-center justify-center shrink-0">
                    <Bot className="w-4 h-4" />
                  </div>
                )}
                <div
                  className={`max-w-2xl rounded-xl px-4 py-3 text-sm whitespace-pre-wrap ${
                    m.role === 'user'
                      ? 'bg-slate-900 text-white'
                      : 'bg-slate-100 text-slate-800 border border-slate-200'
                  }`}
                >
                  <p>{m.content}</p>
                  {m.role === 'assistant' && (m.tools_used.length > 0 || m.supporting_frame_ids.length > 0) && (
                    <div className="mt-2.5 pt-2 border-t border-slate-200/80 text-[11px] text-slate-500 space-y-1">
                      {m.tools_used.length > 0 && <p>Tools: {m.tools_used.join(', ')}</p>}
                      {m.supporting_frame_ids.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1 pt-0.5">
                          <span>Frames:</span>
                          {m.supporting_frame_ids.map((fid) => (
                            <Link
                              key={fid}
                              to={`/frames?frame=${encodeURIComponent(fid)}`}
                              className="font-mono px-1.5 py-0.5 rounded bg-white border border-slate-200 hover:bg-sky-50 text-sky-700"
                            >
                              {fid}
                            </Link>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
                {m.role === 'user' && (
                  <div className="w-8 h-8 rounded-lg bg-sky-600 text-white flex items-center justify-center shrink-0">
                    <User className="w-4 h-4" />
                  </div>
                )}
              </div>
            ))}
            {chatMut.isPending && (
              <div className="text-xs text-slate-500 italic">Querying surveillance database...</div>
            )}
          </div>

          {errorMsg && (
            <div className="mx-5 mb-2 px-3 py-2 rounded bg-red-50 border border-red-200 text-xs text-red-700">
              {errorMsg}
            </div>
          )}

          <form
            onSubmit={(e) => {
              e.preventDefault()
              submit(input)
            }}
            className="p-4 border-t border-slate-200 flex gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about frames, vehicles, alerts, or zones..."
              className="flex-1 px-3.5 py-2 text-sm border border-slate-300 rounded-lg"
            />
            <button
              type="submit"
              disabled={chatMut.isPending || !input.trim()}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800 disabled:opacity-50"
            >
              <Send className="w-4 h-4" /> Send
            </button>
          </form>
        </Card>

        <Card>
          <CardHeader title="Example Questions" subtitle="Click to run" />
          <div className="p-4 space-y-2">
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                onClick={() => submit(s)}
                className="w-full text-left px-3 py-2.5 rounded-lg border border-slate-200 text-xs text-slate-700 hover:bg-slate-50 transition-colors"
              >
                {s}
              </button>
            ))}
          </div>
        </Card>
      </div>
    </div>
  )
}
