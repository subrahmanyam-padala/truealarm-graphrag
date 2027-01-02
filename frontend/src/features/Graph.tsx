import { useEffect, useMemo, useRef, useState } from 'react'
import cytoscape, { type Core, type ElementDefinition } from 'cytoscape'
import { Maximize, Minus, Plus, RotateCcw, Search } from 'lucide-react'
import { useDocument, useGraph, type Graph as Subgraph } from '../api/client'
import { CitationLink } from '../components/Evidence'
import { Button } from '../components/ui/button'
const colors = {
  Product: '#2563eb',
  ControlUnit: '#087d71',
  Protocol: '#854ad9',
  Specification: '#ab620d',
  Configuration: '#137aaf',
  Certification: '#b43a76',
  Fact: '#5b6279',
  Evidence: '#0b758b',
  Document: '#495c78',
}
const short = (id: string) => (id.length > 24 ? id.slice(0, 10) + '…' : id)
const human = (s: string) => s.replaceAll('_', ' ').toLowerCase()
function Canvas({ data, select }: { data: Subgraph; select: (id: string) => void }) {
  const host = useRef<HTMLDivElement>(null)
  const instance = useRef<Core | null>(null)
  useEffect(() => {
    if (!host.current) return
    const elements: ElementDefinition[] = [
      ...data.nodes.map((n) => ({
        data: { id: n.canonical_id, label: short(n.canonical_id), color: colors[n.entity_type] },
      })),
      ...data.edges.map((e) => ({
        data: { id: e.fact_id, source: e.subject, target: e.object, label: human(e.predicate) },
      })),
    ]
    const cy = cytoscape({
      container: host.current,
      elements,
      minZoom: 0.25,
      maxZoom: 2.4,
      wheelSensitivity: 0.18,
      layout: {
        name: 'cose',
        animate: false,
        fit: true,
        padding: 35,
        nodeRepulsion: 10000,
        idealEdgeLength: 125,
      },
      style: [
        {
          selector: 'node',
          style: {
            'background-color': 'data(color)',
            label: 'data(label)',
            'font-size': 14,
            'font-weight': 600,
            'text-valign': 'center',
            'text-halign': 'center',
            color: '#fff',
            shape: 'round-rectangle',
            width: 112,
            height: 42,
          },
        },
        {
          selector: 'edge',
          style: {
            'curve-style': 'bezier',
            'line-color': '#8294ab',
            'target-arrow-color': '#8294ab',
            'target-arrow-shape': 'triangle',
            width: 2,
            label: 'data(label)',
            'font-size': 11,
            color: '#64748b',
            'text-background-color': '#ffffff',
            'text-background-opacity': 1,
            'text-background-padding': '3px',
            'text-rotation': 'autorotate',
          },
        },
        {
          selector: ':selected',
          style: {
            'border-width': 3,
            'border-color': '#38bdf8',
            'line-color': '#2563eb',
            'target-arrow-color': '#2563eb',
          },
        },
      ],
    })
    instance.current = cy
    cy.on('tap', 'node, edge', (e) => select(e.target.id()))
    const resize = new ResizeObserver(() => cy.resize())
    resize.observe(host.current)
    return () => {
      resize.disconnect()
      cy.destroy()
      instance.current = null
    }
  }, [data, select])
  function zoom(factor: number) {
    const cy = instance.current
    if (cy)
      cy.zoom({
        level: cy.zoom() * factor,
        renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 },
      })
  }
  return (
    <div className="network">
      <div
        ref={host}
        className="cy"
        role="img"
        aria-label="Directed graph. Select a node or relationship using the inspection list below."
      />
      <div className="zoom">
        <Button variant="icon" aria-label="Zoom in" onClick={() => zoom(1.2)}>
          <Plus />
        </Button>
        <Button variant="icon" aria-label="Zoom out" onClick={() => zoom(1 / 1.2)}>
          <Minus />
        </Button>
        <Button
          variant="icon"
          aria-label="Fit graph"
          onClick={() => instance.current?.fit(undefined, 35)}
        >
          <Maximize />
        </Button>
        <Button
          variant="icon"
          aria-label="Reset layout"
          onClick={() =>
            instance.current?.layout({ name: 'cose', animate: false, fit: true, padding: 35 }).run()
          }
        >
          <RotateCcw />
        </Button>
      </div>
    </div>
  )
}
export default function Graph() {
  const [input, setInput] = useState('')
  const [sku, setSku] = useState('')
  const [type, setType] = useState('')
  const [id, setId] = useState('')
  const [filter, setFilter] = useState('')
  const graph = useGraph(sku)
  const doc = useDocument()
  const data = useMemo(() => {
    const edges = (graph.data?.edges || []).filter((e) => !type || e.predicate === type)
    const nodes = (graph.data?.nodes || []).filter(
      (n) =>
        !type || edges.some((e) => e.subject === n.canonical_id || e.object === n.canonical_id),
    )
    return { edges, nodes }
  }, [graph.data, type])
  const node = data.nodes.find((n) => n.canonical_id === id)
  const edge = data.edges.find((e) => e.fact_id === id)
  const related = edge ? [edge] : data.edges.filter((e) => e.subject === id || e.object === id)
  const refs = doc.data?.evidence.filter((c) =>
    related.some((e) => e.evidence_ids.includes(c.evidence_id)),
  )
  const matches = (value: string) => value.toLowerCase().includes(filter.toLowerCase())
  return (
    <div className="page">
      <div className="title">
        <h2>Explore verified relationships</h2>
        <p>Search a product number or inspect the displayed neighborhood.</p>
      </div>
      <form
        className="row wrap panel"
        onSubmit={(e) => {
          e.preventDefault()
          setSku(input.trim())
          setType('')
          setId('')
        }}
      >
        <input
          aria-label="SKU"
          placeholder="Enter a SKU"
          maxLength={32}
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <Button variant="primary">
          <Search size={16} />
          Search
        </Button>
        <Button
          type="button"
          onClick={() => {
            setSku('')
            setInput('')
            setType('')
            setId('')
            setFilter('')
          }}
        >
          Reset
        </Button>
        <select
          aria-label="Relationship type"
          value={type}
          onChange={(e) => {
            setType(e.target.value)
            setId('')
          }}
        >
          <option value="">All relationships</option>
          {[...new Set(graph.data?.edges?.map((e) => e.predicate))].sort().map((v) => (
            <option key={v} value={v}>
              {human(v)}
            </option>
          ))}
        </select>
      </form>
      {graph.isPending ? (
        <p role="status">Loading graph…</p>
      ) : graph.isError ? (
        <p role="alert">{graph.error.message}</p>
      ) : !data.nodes.length ? (
        <p>No matching nodes in this neighborhood.</p>
      ) : (
        <div className="split graph">
          <section className="panel">
            <h3>
              Displayed subgraph · {data.nodes.length} nodes · {data.edges.length} edges
            </h3>
            <Canvas data={data} select={setId} />
            <div className="row wrap legend">
              {[...new Set(data.nodes.map((n) => n.entity_type))].map((t) => (
                <small key={t}>
                  <i style={{ background: colors[t] }} />
                  {t}
                </small>
              ))}
            </div>
          </section>
          <section className="panel">
            <h3>Inspect selection</h3>
            {node || edge ? (
              <>
                <h4>{node?.canonical_id || edge?.object_label}</h4>
                {Object.entries(node || edge || {}).map(([key, value]) => (
                  <div className="property" key={key}>
                    <small>{human(key)}</small>
                    <div>{typeof value === 'object' ? JSON.stringify(value) : String(value)}</div>
                  </div>
                ))}
                <h3>Supporting evidence</h3>
                {refs?.map((c) => (
                  <CitationLink key={c.evidence_id} citation={c} />
                ))}
                {!refs?.length && <p>Evidence unavailable.</p>}
              </>
            ) : (
              <p>Select a node or relationship.</p>
            )}
            <input
              aria-label="Find entity"
              placeholder="Find entity in subgraph"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            />
            <div className="records">
              {data.nodes
                .filter((n) =>
                  matches([n.canonical_id, n.category, ...n.original_values].join(' ')),
                )
                .map((n) => (
                  <button
                    key={n.canonical_id}
                    aria-pressed={n === node}
                    onClick={() => setId(n.canonical_id)}
                  >
                    {short(n.canonical_id)} · {n.category}
                  </button>
                ))}
              {data.edges
                .filter((e) => matches(e.subject + e.object + e.predicate))
                .map((e) => (
                  <button
                    key={e.fact_id}
                    aria-pressed={e === edge}
                    onClick={() => setId(e.fact_id)}
                  >
                    {short(e.subject)} → {human(e.predicate)} → {short(e.object)}
                  </button>
                ))}
            </div>
          </section>
        </div>
      )}
    </div>
  )
}
