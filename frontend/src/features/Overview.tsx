import {
  BarChart,
  Bar,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
} from 'recharts'
import { useHealth, useOverview, useDocument } from '../api/client'
export default function Overview() {
  const health = useHealth(),
    overview = useOverview(),
    doc = useDocument()
  const h = health.isError ? undefined : health.data
  const v = overview.isError ? undefined : overview.data
  const stats = [
    ['Domain entities', v?.entities],
    ['Verified facts', v?.facts],
    ['Graph nodes', v?.nodes],
    ['Relationships', v?.relationships],
    ['Evidence records', doc.data?.evidence.length],
    ['Indexed vectors', h?.embedded_evidence_count],
    ['Dimensions', h?.embedding_dimensions],
    ['PDF pages', doc.data?.page_count],
  ] as const
  const checks = [
    ['FastAPI', !!h],
    ['Neo4j', h?.neo4j === 'connected'],
    ['Source', h?.source_ready],
    ['Vector index', h?.vector_index_ready],
    ['Graph', h?.graph_ready],
    ['Retrieval', h?.retrieval_ready],
    ['QA', h?.qa_ready],
    ['Gemini', h?.gemini_model_confirmed],
  ] as const
  const rows = v?.benchmark.map((r) => ({
    ...r,
    recall: +(100 * r.recall).toFixed(2),
    precision: +(100 * r.precision).toFixed(2),
  }))
  return (
    <div className="page">
      <div className="title">
        <h2>Service health</h2>
        <p>Live readiness and verified build records</p>
      </div>
      {health.isError && <p role="alert">{health.error.message}</p>}
      {overview.isError && <p role="alert">{overview.error.message}</p>}
      <section className="panel">
        <div className="checks">
          {checks.map(([name, ready]) => (
            <div key={name}>
              {name}
              <span className={'status ' + (ready ? 'good' : 'warn')}>
                <i />
                {health.isPending ? 'Checking' : ready ? 'Ready' : 'Unavailable'}
              </span>
            </div>
          ))}
        </div>
        <div className="row wrap">
          <small>Gemini · {h?.gemini_model || 'Unavailable'}</small>
          <small>Encoder · {h?.embedding_model || 'Unavailable'}</small>
          <small>Index · {h?.vector_index_name || 'Unavailable'}</small>
        </div>
        {h?.gemini_last_error && <p className="notice">{h.gemini_last_error}</p>}
      </section>
      <div className="stats">
        {stats.map(([label, n]) => (
          <div key={label} className="panel">
            <small>{label}</small>
            <strong>{n?.toLocaleString() ?? '—'}</strong>
          </div>
        ))}
      </div>
      <section className="panel">
        <h3>Historical retrieval benchmark</h3>
        {!rows?.length ? (
          <p>{overview.isPending ? 'Loading benchmark…' : 'No saved benchmark available.'}</p>
        ) : (
          <>
            <p>{rows[0].cases} questions per mode · Native Neo4j and NumPy comparison</p>
            <div className="charts">
              {[true, false].map((quality) => (
                <div key={String(quality)}>
                  <h4>{quality ? 'Evidence coverage (%)' : 'Median latency (ms)'}</h4>
                  <ResponsiveContainer width="100%" height={255}>
                    <BarChart data={rows} margin={{ left: -15, right: 6 }}>
                      <CartesianGrid vertical={false} stroke="var(--line)" />
                      <XAxis dataKey="mode" tick={{ fontSize: 11, fill: 'var(--muted)' }} />
                      <YAxis
                        domain={quality ? [0, 100] : [0, 'auto']}
                        tick={{ fontSize: 11, fill: 'var(--muted)' }}
                      />
                      <Tooltip
                        contentStyle={{ background: 'var(--surface)', color: 'var(--text)' }}
                      />
                      <Legend />
                      <Bar
                        dataKey={quality ? 'recall' : 'numpy_ms'}
                        name={quality ? 'Recall' : 'NumPy'}
                        fill="#3479ed"
                        isAnimationActive={false}
                      />
                      <Bar
                        dataKey={quality ? 'precision' : 'neo4j_ms'}
                        name={quality ? 'Precision' : 'Neo4j'}
                        fill="#17978b"
                        isAnimationActive={false}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ))}
            </div>
            <details>
              <summary>Benchmark values</summary>
              {rows.map((r) => (
                <p key={r.mode}>
                  {r.mode} · Recall {r.recall}% · Precision {r.precision}% · NumPy {r.numpy_ms} ms ·
                  Neo4j {r.neo4j_ms} ms
                </p>
              ))}
            </details>
          </>
        )}
      </section>
    </div>
  )
}
