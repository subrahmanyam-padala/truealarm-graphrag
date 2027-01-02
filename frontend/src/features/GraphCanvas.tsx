import { useLayoutEffect, useRef } from 'react'
import cytoscape, { type Core, type ElementDefinition, type Position } from 'cytoscape'
import { Focus, Maximize, Minimize, Minus, Plus, RotateCcw } from 'lucide-react'
import type { Graph as Subgraph } from '../api/client'
import { Button } from '../components/ui/button'

export const colors = {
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
export const human = (s: string) => s.replaceAll('_', ' ').toLowerCase()
export function label(node: Subgraph['nodes'][number]) {
  if (node.entity_type === 'Product') return node.canonical_id
  const name =
    node.canonical_id.length <= 24
      ? node.canonical_id
      : node.entity_type === 'Configuration'
        ? node.original_values[0] || node.category
        : node.category
  const text = name.replace(/^\s*\u2022\s*/, '')
  return text.length > 22 ? text.slice(0, 20).trimEnd() + '…' : text
}

// A searched product often connects to every other node, with multiple directed
// facts per pair. Give each neighbor a single position around the product.
function arrange(cy: Core) {
  const nodes = cy.nodes()
  const hub = nodes.filter((n) => n.neighborhood().nodes().length === nodes.length - 1).first()
  const ratio = Math.max(0.75, Math.min(2.8, cy.width() / cy.height()))
  const count = nodes.length - 1
  const width = Math.max(480, Math.sqrt(nodes.length) * 190 * Math.sqrt(ratio))
  const height = width / ratio
  if (hub.length && count > 0) {
    const neighbors = nodes.difference(hub).nodes()
    const positions: Record<string, Position> = { [hub.id()]: { x: 0, y: 0 } }
    neighbors.forEach((node, i) => {
      if (cy.width() < 600 && count >= 6) {
        // Two columns leave room for the center and its labels on portrait screens.
        const rows = Math.floor(count / 2)
        const y = (Math.floor(i / 2) - (rows - 1) / 2) * 86
        positions[node.id()] =
          i === 2 * rows ? { x: 0, y: -(rows + 1) * 43 } : { x: i % 2 ? 188 : -188, y }
        return
      }
      const angle = (2 * Math.PI * i) / count
      // A rounded perimeter gives labels more room at the top and bottom.
      const x = Math.cos(angle)
      const y = Math.sin(angle)
      const scale = Math.pow(x ** 4 + y ** 4, -0.25)
      positions[node.id()] = { x: (x * scale * width) / 2, y: (y * scale * height) / 2 }
    })
    cy.layout({ name: 'preset', positions, fit: false, animate: false }).run()
  } else {
    cy.layout({
      name: 'cose',
      fit: false,
      animate: false,
      randomize: false,
      boundingBox: { x1: 0, y1: 0, w: width, h: height },
      nodeRepulsion: 26000,
      nodeOverlap: 24,
      idealEdgeLength: 190,
      componentSpacing: 100,
      gravity: 0.35,
    }).run()
  }
  // The layout bounds apply to centers. Separate close nodes after scaling
  // to the viewport aspect ratio, without resizing their labels or bodies.
  for (let pass = 0; pass < 8; pass++) {
    nodes.forEach((a, i) => {
      for (let j = i + 1; j < nodes.length; j++) {
        const b = nodes[j]
        const dx = b.position('x') - a.position('x')
        const dy = b.position('y') - a.position('y')
        const gapX = (a.width() + b.width()) / 2 + 24 - Math.abs(dx)
        const gapY = 76 - Math.abs(dy)
        if (gapX <= 0 || gapY <= 0) continue
        const axis = gapX < gapY ? 'x' : 'y'
        const offset = axis === 'x' ? gapX * Math.sign(dx || 1) : gapY * Math.sign(dy || 1)
        a.position(axis, a.position(axis) - offset / 2)
        b.position(axis, b.position(axis) + offset / 2)
      }
    })
  }
  fit(cy)
}

function fit(cy: Core) {
  const compact = cy.width() < 600
  cy.fit(undefined, compact ? 26 : 54)
  if (cy.zoom() > 1.25) {
    cy.zoom(1.25)
    cy.center()
  }
  // Keep fitted content clear of the floating toolbar.
  cy.panBy(compact ? { x: 0, y: -22 } : { x: -24, y: 0 })
}

function highlight(cy: Core, id: string) {
  const item = cy.getElementById(id)
  cy.elements().removeClass('focused dimmed current')
  if (!item.length) return
  const adjacent = item.nodes().length
    ? item.closedNeighborhood()
    : item.union(item.edges().connectedNodes())
  adjacent.addClass('focused')
  item.addClass('current')
  cy.elements().difference(adjacent).addClass('dimmed')
}

type Props = {
  data: Subgraph
  selected: string
  select: (id: string) => void
  expanded: boolean
  toggle: () => void
}

export default function GraphCanvas({ data, selected, select, expanded, toggle }: Props) {
  const host = useRef<HTMLDivElement>(null)
  const instance = useRef<Core | null>(null)
  const selection = useRef(selected)
  const onSelect = useRef(select)
  useLayoutEffect(() => {
    onSelect.current = select
  }, [select])
  const previous = useRef<{ zoom: number; pan: Position; positions: Map<string, Position> } | null>(
    null,
  )
  const size = useRef({ width: 0, height: 0 })

  useLayoutEffect(() => {
    const element = host.current!
    const elements: ElementDefinition[] = [
      ...data.nodes.map((n, i) => {
        const text = label(n)
        const angle = (2 * Math.PI * i) / data.nodes.length
        return {
          data: {
            id: n.canonical_id,
            label: text,
            color: colors[n.entity_type],
            width: Math.max(112, text.length * 8 + 24),
          },
          position: { x: 300 * Math.cos(angle), y: 240 * Math.sin(angle) },
        }
      }),
      ...data.edges.map((e) => ({
        data: { id: e.fact_id, source: e.subject, target: e.object, label: human(e.predicate) },
      })),
    ]
    const dark = document.documentElement.classList.contains('dark')
    const cy = cytoscape({
      container: element,
      elements,
      layout: { name: 'preset', fit: false },
      minZoom: 0.15,
      maxZoom: 2.5,
      wheelSensitivity: 0.18,
      style: [
        {
          selector: 'node',
          style: {
            'background-color': 'data(color)',
            label: 'data(label)',
            'font-size': 15,
            'font-weight': 600,
            'text-valign': 'center',
            'text-halign': 'center',
            color: '#fff',
            shape: 'round-rectangle',
            width: 'data(width)',
            height: 44,
          },
        },
        {
          selector: 'edge',
          style: {
            'curve-style': 'bezier',
            'control-point-step-size': 58,
            'line-color': dark ? '#93a8c4' : '#7890ae',
            'target-arrow-color': dark ? '#93a8c4' : '#7890ae',
            'target-arrow-shape': 'triangle',
            'arrow-scale': 1.2,
            width: 2,
            label: data.edges.length <= 6 ? 'data(label)' : '',
            'font-size': 13,
            'font-weight': 600,
            color: dark ? '#e2ecfc' : '#374c67',
            'text-background-color': dark ? '#142033' : '#ffffff',
            'text-background-opacity': 1,
            'text-background-padding': '3px',
            'text-rotation': 'autorotate',
          },
        },
        { selector: '.dimmed', style: { opacity: 0.55 } },
        {
          selector: 'edge.focused',
          style: {
            label: 'data(label)',
            width: 3,
            'line-color': dark ? '#87b7ff' : '#195dcc',
            'target-arrow-color': dark ? '#87b7ff' : '#195dcc',
          },
        },
        { selector: 'node.focused', style: { 'border-width': 3, 'border-color': '#38bdf8' } },
        { selector: 'node.current', style: { 'border-width': 5, 'border-color': '#38bdf8' } },
        { selector: 'edge.current', style: { width: 4 } },
      ],
    })
    const theme = new MutationObserver(() => {
      const dark = document.documentElement.classList.contains('dark')
      const neutral = dark ? '#93a8c4' : '#7890ae'
      const accent = dark ? '#87b7ff' : '#195dcc'
      cy.style()
        .selector('edge')
        .style({
          'line-color': neutral,
          'target-arrow-color': neutral,
          color: dark ? '#e2ecfc' : '#374c67',
          'text-background-color': dark ? '#142033' : '#ffffff',
        })
        .selector('edge.focused')
        .style({
          'line-color': accent,
          'target-arrow-color': accent,
        })
        .update()
    })
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
    instance.current = cy
    cy.on('tap', 'node, edge', (e) => onSelect.current(e.target.id()))
    cy.on('mouseover', 'node, edge', (e) => highlight(cy, e.target.id()))
    cy.on('mouseout', 'node, edge', () => highlight(cy, selection.current))
    const resize = () => {
      const { clientWidth: width, clientHeight: height } = element
      if (!width || !height || (width === size.current.width && height === size.current.height))
        return
      size.current = { width, height }
      cy.resize()
      arrange(cy)
    }
    resize()
    const observer = new ResizeObserver(resize)
    observer.observe(element)
    return () => {
      theme.disconnect()
      observer.disconnect()
      cy.destroy()
      instance.current = null
      previous.current = null
      size.current = { width: 0, height: 0 }
    }
  }, [data])

  useLayoutEffect(() => {
    selection.current = selected
    if (instance.current) highlight(instance.current, selected)
  }, [selected, data])

  useLayoutEffect(() => {
    const cy = instance.current
    if (!cy) return
    if (expanded) {
      previous.current = {
        zoom: cy.zoom(),
        pan: { ...cy.pan() },
        positions: new Map(cy.nodes().map((n) => [n.id(), { ...n.position() }] as const)),
      }
    }
    const element = host.current!
    size.current = { width: element.clientWidth, height: element.clientHeight }
    cy.resize()
    if (!expanded && previous.current) {
      const saved = previous.current
      cy.nodes().positions((n) => saved.positions.get(n.id())!)
      cy.viewport({ zoom: saved.zoom, pan: saved.pan })
      previous.current = null
    } else if (expanded) arrange(cy)
  }, [expanded])

  function zoom(factor: number) {
    const cy = instance.current
    if (cy)
      cy.zoom({
        level: Math.min(cy.maxZoom(), Math.max(cy.minZoom(), cy.zoom() * factor)),
        renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 },
      })
  }
  const fullscreenLabel = expanded ? 'Exit Full Screen' : 'Full Screen'
  return (
    <div className="network">
      <div
        ref={host}
        className="cy"
        role="img"
        aria-label="Directed graph. Use the details list to select a node or relationship by keyboard."
      />
      <div className="zoom" role="group" aria-label="Graph controls">
        <Button variant="icon" aria-label="Zoom in" title="Zoom in" onClick={() => zoom(1.2)}>
          <Plus />
        </Button>
        <Button variant="icon" aria-label="Zoom out" title="Zoom out" onClick={() => zoom(1 / 1.2)}>
          <Minus />
        </Button>
        <Button
          variant="icon"
          aria-label="Fit graph"
          title="Fit graph to view"
          onClick={() => instance.current && fit(instance.current)}
        >
          <Focus />
        </Button>
        <Button
          variant="icon"
          aria-label="Reset layout"
          title="Reset layout"
          onClick={() => instance.current && arrange(instance.current)}
        >
          <RotateCcw />
        </Button>
        <Button
          variant="icon"
          aria-label={fullscreenLabel}
          title={fullscreenLabel}
          onClick={toggle}
        >
          {expanded ? <Minimize /> : <Maximize />}
        </Button>
      </div>
    </div>
  )
}
