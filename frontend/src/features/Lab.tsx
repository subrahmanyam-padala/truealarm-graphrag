import { useEffect, useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { FlaskConical, RotateCcw } from 'lucide-react'
import { labels, modes, retrieve, type Mode, type Result } from '../api/client'
import { CitationLink, Paths } from '../components/Evidence'
import { Button } from '../components/ui/button'
type Row = { mode: Mode; result?: Result; error?: string; duration?: number }
export default function Lab() {
  const [query, setQuery] = useState('')
  const [mode, setMode] = useState<Mode>('hybrid')
  const [k, setK] = useState(8)
  const [rows, setRows] = useState<Row[]>([])
  const [selected, setSelected] = useState<Mode>('hybrid')
  const active = useRef<AbortController | null>(null)
  const load = useMutation({
    gcTime: 0,
    mutationFn: async ({ mode, signal }: { mode: Mode; signal: AbortSignal }) => {
      const start = performance.now()
      const result = await retrieve(query, mode, k, signal)
      return { result, duration: performance.now() - start }
    },
    retry: false,
  })
  useEffect(() => () => active.current?.abort(), [])
  function reset() {
    active.current?.abort()
    active.current = null
    setRows([])
    setQuery('')
    setK(8)
  }
  async function run(m: Mode[]) {
    if (active.current) return
    const ctrl = new AbortController()
    active.current = ctrl
    setRows(m.map((mode) => ({ mode })))
    setSelected(m[0])
    // Sequential requests respect the API's bounded capacity.
    for (const mode of m) {
      if (ctrl.signal.aborted) return
      let row: Row
      try {
        row = { mode, ...(await load.mutateAsync({ mode, signal: ctrl.signal })) }
      } catch (e) {
        row = { mode, error: (e as Error).message }
      }
      if (!ctrl.signal.aborted) setRows((r) => r.map((v) => (v.mode === mode ? row : v)))
    }
    if (active.current === ctrl) active.current = null
  }
  const busy = rows.some((r) => !r.error && !r.result)
  const current = rows.find((r) => r.mode === selected)?.result
  return (
    <div className="page">
      <div className="title">
        <h2>Compare retrieval modes</h2>
        <p>Inspect ranked evidence and graph paths for the same question.</p>
      </div>
      <form
        className="panel controls"
        onSubmit={(e) => {
          e.preventDefault()
          run([mode])
        }}
      >
        <label>
          Question
          <input
            required
            disabled={busy}
            maxLength={1000}
            value={query}
            placeholder="Which supervised relay is supported by 4098-9791?"
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <div className="row wrap">
          <label>
            Mode
            <select value={mode} onChange={(e) => setMode(e.target.value as Mode)}>
              {modes.map((m) => (
                <option key={m} value={m}>
                  {labels[m]}
                </option>
              ))}
            </select>
          </label>
          <label>
            Top K
            <input
              type="number"
              disabled={busy}
              min={1}
              max={100}
              value={k}
              onChange={(e) => setK(+e.target.value)}
            />
          </label>
          <Button disabled={busy || !query.trim() || !Number.isInteger(k) || k < 1 || k > 100}>
            Retrieve
          </Button>
          <Button
            type="button"
            variant="primary"
            disabled={busy || !query.trim() || !Number.isInteger(k) || k < 1 || k > 100}
            onClick={() => run(modes)}
          >
            <FlaskConical size={16} />
            Compare all four
          </Button>
          <Button variant="ghost" type="button" onClick={reset}>
            <RotateCcw size={16} />
            Reset
          </Button>
        </div>
      </form>
      {!!rows.length && (
        <div className="results">
          {rows.map((r) => (
            <button
              key={r.mode}
              aria-pressed={selected === r.mode}
              onClick={() => setSelected(r.mode)}
            >
              <strong>{labels[r.mode]}</strong>
              {r.error ? (
                <p role="alert">{r.error}</p>
              ) : r.result ? (
                <>
                  <p>{r.result.evidence?.length ?? 0} evidence records</p>
                  <small>Retrieval {r.result.diagnostics.retrieval_time_ms?.toFixed(1)} ms</small>
                  <small>Request {r.duration?.toFixed(1)} ms</small>
                </>
              ) : (
                <p role="status">Retrieving…</p>
              )}
            </button>
          ))}
        </div>
      )}
      {current && (
        <section className="panel">
          <h3>
            {labels[selected]} · {current.query}
          </h3>
          {current.diagnostics.warnings?.map((w) => (
            <p className="notice" key={w}>
              {w}
            </p>
          ))}
          {!current.evidence?.length && <p>No evidence returned.</p>}
          <Paths paths={current.graph_paths} />
          {current.evidence?.map((e, i) => (
            <article key={e.evidence_id} className="record">
              <div className="row wrap">
                <strong>#{i + 1}</strong>
                <CitationLink citation={e} />
                <small>RRF {e.ranking.score.toFixed(5)}</small>
              </div>
              <p>{e.text}</p>
              <code>{e.evidence_id}</code>
              <div className="row wrap">
                {(['cosine', 'bm25', 'graph'] as const).map(
                  (key) =>
                    e.ranking[key] != null && (
                      <small key={key}>
                        {key === 'graph' ? 'Graph priority' : key.toUpperCase()}{' '}
                        {e.ranking[key]?.toFixed(4)}
                      </small>
                    ),
                )}
              </div>
            </article>
          ))}
          <small>
            Scores describe ranking within each method. Request time includes transport and
            validation.
          </small>
        </section>
      )}
    </div>
  )
}
