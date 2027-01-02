import { ArrowRight, FileText } from 'lucide-react'
import { Link } from 'react-router-dom'
import { locationOf, type Citation, type Path } from '../api/client'
export function CitationLink({ citation }: { citation: Citation }) {
  return (
    <Link
      className="citation"
      to={'/documents?evidence=' + encodeURIComponent(citation.evidence_id)}
      state={{ citation }}
    >
      <FileText size={15} />
      {locationOf(citation)}
    </Link>
  )
}
export function Paths({ paths = [] }: { paths?: Path[] }) {
  if (!paths.length) return null
  return (
    <section className="paths">
      <h3>Verified relationships</h3>
      {paths.map((p) => (
        <div key={p.fact_ids.join('-')} className="path">
          {p.nodes.map((node, i) => (
            <span key={i}>
              {i > 0 && (
                <span className="hop">
                  {p.predicates[i - 1].replaceAll('_', ' ')}
                  <ArrowRight size={19} />
                </span>
              )}
              <code>{node}</code>
            </span>
          ))}
        </div>
      ))}
    </section>
  )
}
