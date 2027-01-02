import { useCallback, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { PanelRightClose, PanelRightOpen, Search } from 'lucide-react'
import { useDocument, useGraph } from '../api/client'
import { CitationLink } from '../components/Evidence'
import { Button } from '../components/ui/button'
import GraphCanvas, { colors, human, label } from './GraphCanvas'

function useFullscreen() {
  const workspace = useRef<HTMLDivElement>(null)
  const [expanded, setExpanded] = useState(false)
  const exit = useCallback(() => {
    if (document.fullscreenElement === workspace.current && workspace.current) {
      void document.exitFullscreen().catch(() => setExpanded(false))
    } else setExpanded(false)
  }, [])

  useLayoutEffect(() => {
    const element = workspace.current
    function sync() {
      setExpanded(document.fullscreenElement === element)
    }
    function escape(event: KeyboardEvent) {
      if (event.key === 'Escape' && !event.defaultPrevented) exit()
    }
    document.addEventListener('fullscreenchange', sync)
    if (expanded) document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('fullscreenchange', sync)
      document.removeEventListener('keydown', escape)
    }
  }, [expanded, exit])

  useLayoutEffect(() => {
    const element = workspace.current
    return () => {
      if (element && document.fullscreenElement === element)
        void document.exitFullscreen().catch(() => {})
    }
  }, [])

  function toggle() {
    if (expanded) return exit()
    const element = workspace.current!
    // Expand immediately so the canvas can save its camera before the browser resizes.
    setExpanded(true)
    if (element.requestFullscreen && document.fullscreenEnabled !== false) {
      void element.requestFullscreen().catch(() => {
        // The same workspace remains expanded in the viewport if native mode is denied.
      })
    }
  }
  return { workspace, expanded, toggle }
}

export default function Graph() {
  const [input, setInput] = useState('')
  const [sku, setSku] = useState('')
  const [type, setType] = useState('')
  const [id, setId] = useState('')
  const [filter, setFilter] = useState('')
  const { workspace, expanded, toggle } = useFullscreen()
  const [details, setDetails] = useState(() => window.innerWidth > 1100)
  const [overlay, setOverlay] = useState(false)
  const showDetails = expanded ? overlay : details
  const select = useCallback(
    (id: string) => {
      setId(id)
      if (expanded) setOverlay(true)
      else setDetails(true)
    },
    [expanded],
  )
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
  const nodes = useMemo(() => new Map(data.nodes.map((n) => [n.canonical_id, n])), [data.nodes])
  const node = nodes.get(id)
  const name = (key: string) => {
    const match = nodes.get(key)
    return match ? label(match) : key
  }
  const edge = data.edges.find((e) => e.fact_id === id)
  const related = edge ? [edge] : data.edges.filter((e) => e.subject === id || e.object === id)
  const refs = doc.data?.evidence.filter((c) =>
    related.some((e) => e.evidence_ids.includes(c.evidence_id)),
  )
  const matches = (value: string) => value.toLowerCase().includes(filter.toLowerCase())
  return (
    <div ref={workspace} className={'page graph-workspace' + (expanded ? ' expanded' : '')}>
      <div className="title">
        <h2>Explore verified relationships</h2>
      </div>
      <form
        className="row wrap panel graph-search"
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
      {expanded && (graph.isPending || graph.isError || !data.nodes.length) && (
        <Button onClick={toggle}>Exit Full Screen</Button>
      )}
      {graph.isPending ? (
        <p role="status">Loading graph…</p>
      ) : graph.isError ? (
        <p role="alert">{graph.error.message}</p>
      ) : !data.nodes.length ? (
        <p>No matching nodes in this neighborhood.</p>
      ) : (
        <div className={'graph' + (showDetails ? ' with-details' : '')}>
          <section className="panel graph-main">
            <div className="row graph-status">
              <h3>
                Displayed subgraph · {data.nodes.length} nodes · {data.edges.length} edges
              </h3>
              <Button
                aria-controls="graph-details"
                aria-expanded={showDetails}
                onClick={() => (expanded ? setOverlay(!overlay) : setDetails(!details))}
              >
                {showDetails ? <PanelRightClose size={16} /> : <PanelRightOpen size={16} />}
                {showDetails ? 'Hide details' : 'Show details'}
              </Button>
            </div>
            <GraphCanvas
              data={data}
              selected={id}
              select={select}
              expanded={expanded}
              toggle={() => {
                setOverlay(false)
                toggle()
              }}
            />
            <div className="row wrap legend">
              {[...new Set(data.nodes.map((n) => n.entity_type))].map((t) => (
                <small key={t}>
                  <i style={{ background: colors[t] }} />
                  {t}
                </small>
              ))}
            </div>
          </section>
          <section
            className="panel graph-details"
            id="graph-details"
            hidden={!showDetails}
            aria-label="Graph details"
          >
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
                    title={n.canonical_id}
                    onClick={() => select(n.canonical_id)}
                  >
                    {label(n)} · {n.category}
                  </button>
                ))}
              {data.edges
                .filter((e) => matches(e.subject + e.object + e.predicate))
                .map((e) => (
                  <button
                    key={e.fact_id}
                    aria-pressed={e === edge}
                    title={e.predicate}
                    onClick={() => select(e.fact_id)}
                  >
                    {name(e.subject)} → {human(e.predicate)} → {name(e.object)}
                  </button>
                ))}
            </div>
          </section>
        </div>
      )}
    </div>
  )
}
