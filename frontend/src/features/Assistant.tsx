import { useEffect, useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import {
  ArrowUp,
  ArrowUpRight,
  Copy,
  Check,
  FileText,
  GitBranch,
  Layers,
  Plus,
  RotateCcw,
  ShieldCheck,
  Square,
  Waypoints,
  Radio,
  LoaderCircle,
} from 'lucide-react'
import { ask, labels, modes, useDocument, useHealth, type Answer, type Mode } from '../api/client'
import { Button } from '../components/ui/button'
import { CitationLink, Paths } from '../components/Evidence'
const suggestions = [
  [GitBranch, 'Relay compatibility', 'Which supervised relay is supported by 4098-9791?'],
  [
    Waypoints,
    'Connection paths',
    'Which relays are reachable through compatible bases for heat sensor 4098-9734?',
  ],
  [
    Layers,
    'Power requirements',
    'Compare the power supply requirements of 4098-9791 with 2098-9737 and 4098-9780 with 4098-9860.',
  ],
  [
    Radio,
    'Protocol restrictions',
    'Which communication protocol and control units support 4098-9734?',
  ],
] as const
type Turn = { question: string; mode: Mode; answer?: Answer; error?: string }
export function AnswerCard({ answer: a }: { answer: Answer }) {
  const [copied, setCopied] = useState('')
  const title = {
    answered: 'Validated',
    ambiguous: 'Ambiguous identifiers',
    conflict: 'Conflicting evidence',
    insufficient_evidence: 'Insufficient evidence',
    generation_failed: 'Generation failed',
  }[a.status]
  return (
    <article className="answer">
      <div className="row">
        <span className="assistant-label">
          <Waypoints size={18} />
          TrueAlarm AI
        </span>
        <span className={'status ' + (a.status === 'answered' ? 'good' : 'warn')}>
          <ShieldCheck size={15} />
          {title}
        </span>
        <div className="spacer" />
        <Button
          variant="icon"
          aria-label="Copy answer"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(a.answer)
              setCopied('Copied')
            } catch {
              setCopied('Clipboard unavailable')
            }
          }}
        >
          {copied === 'Copied' ? <Check /> : <Copy />}
        </Button>
      </div>
      {copied && <small role="status">{copied}</small>}
      <p className="answer-text">{a.answer}</p>
      <div className="row wrap citations">
        {a.citations?.map((c) => (
          <CitationLink citation={c} key={c.evidence_id} />
        ))}
      </div>
      <Paths paths={a.graph_paths} />
      {!!a.warnings?.length && (
        <div className="notice">
          {a.warnings.map((w) => (
            <p key={w}>{w}</p>
          ))}
        </div>
      )}
      {!!a.claims?.length && (
        <details>
          <summary>Claims and sources ({a.claims.length})</summary>
          {a.claims.map((c, i) => (
            <div key={i} className="claim">
              <p>{c.text}</p>
              {c.qualifications?.map((q) => (
                <small key={q}>{q}</small>
              ))}
              <div className="row wrap citations">
                {a.citations
                  ?.filter((ref) => c.evidence_ids.includes(ref.evidence_id))
                  .map((ref) => (
                    <CitationLink key={ref.evidence_id} citation={ref} />
                  ))}
              </div>
            </div>
          ))}
        </details>
      )}
      {a.diagnostics && (
        <details>
          <summary>Response diagnostics</summary>
          <p>
            {labels[a.retrieval_mode]} · {a.diagnostics.model || 'Local response'} ·{' '}
            {a.diagnostics.total_time_ms ?? '—'} ms · {a.diagnostics.attempts} generation attempts
          </p>
        </details>
      )}
    </article>
  )
}
export default function Assistant() {
  const [turns, setTurns] = useState<Turn[]>([])
  const [mode, setMode] = useState<Mode>('hybrid')
  const [input, setInput] = useState('')
  const [error, setError] = useState('')
  const active = useRef<AbortController | null>(null)
  const end = useRef<HTMLDivElement>(null)
  const doc = useDocument()
  const health = useHealth()
  const mutation = useMutation({
    gcTime: 0,
    mutationFn: ({ question, mode, signal }: Turn & { signal: AbortSignal }) =>
      ask(question, mode, signal),
    retry: false,
  })
  useEffect(() => () => active.current?.abort(), [])
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: 'nearest' })
  }, [turns])
  function send(question: string, selected = mode) {
    if (active.current) return
    if (!question.trim() || question.trim().length > 1000) {
      setError('Enter a question of 1–1000 characters.')
      return
    }
    const ctrl = new AbortController()
    active.current = ctrl
    const turn = { question: question.trim(), mode: selected }
    setTurns((t) => [...t, turn])
    setInput('')
    setError('')
    mutation.mutateAsync({ ...turn, signal: ctrl.signal }).then(
      (answer) => finish({ answer }),
      (e) => finish({ error: ctrl.signal.aborted ? 'Request cancelled.' : e.message }),
    )
    function finish(update: Partial<Turn>) {
      if (active.current !== ctrl) return
      active.current = null
      setTurns((t) => t.map((item) => (item === turn ? { ...item, ...update } : item)))
    }
  }
  function reset() {
    active.current?.abort()
    active.current = null
    setTurns([])
    setError('')
    setInput('')
    mutation.reset()
  }
  const busy = turns.some((t) => !t.error && !t.answer)
  return (
    <div className="assistant">
      <div className="chat-tools row">
        <span className="doc-label">
          <FileText size={16} />
          {doc.data?.filename || 'Source document'}
          {doc.data?.revision && <small>Rev. {doc.data.revision}</small>}
        </span>
        <div className="spacer" />
        <Button variant="ghost" onClick={reset}>
          <Plus size={17} />
          New chat
        </Button>
      </div>
      {health.data && !health.data.qa_ready && (
        <p className="notice">
          Answer generation unavailable. Check System Overview for service status.
        </p>
      )}
      <div className="chat-content" aria-live="polite">
        {!turns.length ? (
          <div className="welcome">
            <div className="mark">
              <Waypoints size={32} />
            </div>
            <h2>Ask your datasheet</h2>
            <p>Explore specifications, compatibility and verified product relationships.</p>
            <div className="suggestions">
              {suggestions.map(([Icon, name, q]) => (
                <button key={name} onClick={() => send(q)}>
                  <div className="row">
                    <Icon size={18} />
                    <strong>{name}</strong>
                    <span className="spacer" />
                    <ArrowUpRight size={16} />
                  </div>
                  <p>{q}</p>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="history">
            {turns.map((t, i) => (
              <div key={i}>
                <div className="question">{t.question}</div>
                {t.answer ? (
                  <AnswerCard answer={t.answer} />
                ) : t.error ? (
                  <div role="alert" className="row wrap">
                    {t.error}
                    <Button disabled={busy} onClick={() => send(t.question, t.mode)}>
                      <RotateCcw size={16} />
                      Retry
                    </Button>
                  </div>
                ) : (
                  <p className="row" role="status">
                    <LoaderCircle className="spin" />
                    Retrieving evidence and validating the answer…
                  </p>
                )}
              </div>
            ))}
            <div ref={end} />
          </div>
        )}
      </div>
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault()
          send(input)
        }}
      >
        <textarea
          aria-label="Question"
          placeholder="Ask a technical question…"
          rows={2}
          maxLength={1000}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              send(input)
            }
          }}
        />
        {error && <p role="alert">{error}</p>}
        <div className="row">
          <select
            aria-label="Retrieval mode"
            value={mode}
            onChange={(e) => setMode(e.target.value as Mode)}
          >
            {modes.map((m) => (
              <option key={m} value={m}>
                {labels[m]}
              </option>
            ))}
          </select>
          <div className="spacer" />
          <small>{input.length}/1000</small>
          {busy ? (
            <Button
              type="button"
              variant="primary"
              aria-label="Cancel request"
              onClick={() => {
                active.current?.abort()
                active.current = null
                setTurns((t) =>
                  t.map((item) =>
                    item.answer || item.error ? item : { ...item, error: 'Request cancelled.' },
                  ),
                )
              }}
            >
              <Square size={16} />
            </Button>
          ) : (
            <Button variant="primary" aria-label="Send question">
              <ArrowUp size={19} />
            </Button>
          )}
        </div>
      </form>
      <small className="footnote">
        Each question is answered independently from the source document.
      </small>
    </div>
  )
}
