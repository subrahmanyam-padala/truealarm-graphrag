import { lazy, Suspense, useState } from 'react'
import { useLocation, useSearchParams } from 'react-router-dom'
import { Search, FileText } from 'lucide-react'
import { useDocument, locationOf, matching, type Citation } from '../api/client'
const Viewer = lazy(() => import('./PdfViewer'))
export default function Documents() {
  const doc = useDocument()
  const [params, setParams] = useSearchParams()
  const state = useLocation().state as { citation?: Citation } | null
  const [text, setText] = useState('')
  const [exact, setExact] = useState(false)
  const [type, setType] = useState('')
  const [filter, setFilter] = useState('')
  if (doc.isError) return <p role="alert">{doc.error.message}</p>
  if (!doc.data) return <p role="status">Loading source records…</p>
  const data = doc.data
  const id = params.get('evidence')
  const selected = data.evidence.find(
    (e) => e.evidence_id === id && (!state?.citation || matching(state.citation, e)),
  )
  const page =
    selected?.page_number ||
    Math.max(1, Math.min(data.page_count, Math.trunc(Number(params.get('page'))) || 1))
  const query = text.trim().toLowerCase()
  const found = data.evidence.filter(
    (e) =>
      (!filter || e.page_number === Number(filter)) &&
      (!type || e.content_type === type) &&
      (!query ||
        (exact
          ? e.text
              .toLowerCase()
              .match(/\b\d{4}-\d{4}(?:-[a-z0-9]+)?\b/g)
              ?.includes(query)
          : e.text.toLowerCase().includes(query))),
  )
  return (
    <div className="page">
      <div className="title">
        <h2>{data.filename}</h2>
        <p>
          Revision {data.revision || '—'} · {data.revision_date} · {data.page_count} pages ·{' '}
          {data.tables} tables
        </p>
      </div>
      {id && !selected && (
        <p role="alert">The selected citation does not match the current document.</p>
      )}
      <div className="split documents">
        <section className="panel">
          <div className="row">
            <Search size={17} />
            <input
              type="search"
              placeholder="Search evidence or SKU"
              aria-label="Search evidence"
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          </div>
          <div className="row wrap">
            <label>
              <input type="checkbox" checked={exact} onChange={(e) => setExact(e.target.checked)} />{' '}
              Exact SKU
            </label>
            <select
              aria-label="Filter by page"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="">All pages</option>
              {Array.from({ length: data.page_count }, (_, i) => (
                <option key={i} value={i + 1}>
                  Page {i + 1}
                </option>
              ))}
            </select>
            <select
              aria-label="Evidence type"
              value={type}
              onChange={(e) => setType(e.target.value)}
            >
              <option value="">All types</option>
              <option value="table_row">Table rows</option>
              <option value="narrative">Narrative</option>
            </select>
          </div>
          <small>{found.length} matching records</small>
          <div className="records">
            {found.map((e) => (
              <button
                key={e.evidence_id}
                aria-pressed={e === selected}
                onClick={() => setParams({ evidence: e.evidence_id })}
              >
                <strong>{locationOf(e)}</strong>
                <span>{e.text}</span>
              </button>
            ))}
          </div>
          {!!data.warnings.length && (
            <details>
              <summary>Extraction warnings ({data.warnings.length})</summary>
              {data.warnings.map((w, i) => (
                <p key={i}>{w.message}</p>
              ))}
            </details>
          )}
        </section>
        <section className="panel">
          {selected && (
            <div className="selected">
              <h3>
                <FileText size={17} />
                {locationOf(selected)}
              </h3>
              <p>{selected.text}</p>
              <code>{selected.evidence_id}</code>
            </div>
          )}
          <Suspense fallback={<p role="status">Loading PDF viewer…</p>}>
            <Viewer
              id={data.document_id}
              page={page}
              pages={data.page_count}
              change={(n) => setParams({ page: String(n) })}
            />
          </Suspense>
        </section>
      </div>
    </div>
  )
}
