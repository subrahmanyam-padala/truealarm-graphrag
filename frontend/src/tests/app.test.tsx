import { act, configure, render, screen, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { expect, it, vi } from 'vitest'
import App from '../app/App'
import { answer, fixture } from './fixtures'
import { validate } from '../api/client'
vi.mock('recharts', () => ({}))
vi.mock('../features/PdfViewer', () => ({
  default: ({ page }: { page: number }) => <div>PDF {page}</div>,
}))
const graphInstances = vi.hoisted(() => [] as import('cytoscape').Core[])
vi.mock('cytoscape', async (importOriginal) => {
  const { default: cytoscape } = await importOriginal<{ default: typeof import('cytoscape') }>()
  return {
    default: (options: cytoscape.CytoscapeOptions) => {
      const cy = cytoscape({ ...options, container: undefined, headless: true, styleEnabled: true })
      graphInstances.push(cy)
      return cy
    },
  }
})
configure({ asyncUtilTimeout: 5000 })

function renderApp(
  path = '/assistant',
  handler: (url: string, ...options: RequestInit[]) => Promise<Response> = (url: string) =>
    Promise.resolve(Response.json(fixture(url))),
) {
  const fetch = vi.fn((url: string, ...options: RequestInit[]) => handler(url, ...options))
  vi.stubGlobal('fetch', fetch)
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
    },
  )
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return fetch
}
const click = (name: string) => fireEvent.click(screen.getByRole('button', { name }))
const question = () => screen.getByRole('textbox', { name: 'Question' })
const send = () => {
  fireEvent.change(question(), { target: { value: 'fixture' } })
  click('Send question')
}
it('redirects, collapses navigation and persists theme', async () => {
  renderApp('/')
  expect((await screen.findAllByText('Online'))[0]).toBeInTheDocument()
  click('Collapse sidebar')
  click('Dark mode')
  expect(localStorage.getItem('theme')).toBe('dark')
  fireEvent.click(screen.getByRole('link', { name: 'System Overview' }))
  expect(
    await screen.findByText('No saved benchmark available.', {}, { timeout: 5000 }),
  ).toBeVisible()
})
it('validates input and selects a mode', async () => {
  const f = renderApp()
  expect(() => validate('x'.repeat(1001))).toThrow()
  click('Send question')
  expect(screen.getByRole('alert')).toHaveTextContent('1–1000')
  fireEvent.change(screen.getByLabelText('Retrieval mode'), { target: { value: 'graph' } })
  send()
  expect(await screen.findByText('Fixture answer')).toBeVisible()
  expect(f.mock.calls.find((c) => c[0].endsWith('/ask'))?.[1]).toMatchObject({
    body: JSON.stringify({ question: 'fixture', mode: 'graph' }),
  })
  fireEvent.click(screen.getByText('Claims and sources (1)'))
  expect(screen.getByText('Fixture claim')).toBeVisible()
  fireEvent.click(screen.getAllByText('Page 1 · Table 2 · Row 3')[0])
  expect(await screen.findByText('PDF 1')).toBeVisible()
})
it('clears a conversation without sending another request', async () => {
  const fetch = renderApp()
  send()
  expect(await screen.findByText('Fixture answer')).toBeVisible()
  click('New chat')
  expect(screen.queryByText('Fixture answer')).toBeNull()
  expect(question()).toHaveValue('')
  expect(fetch.mock.calls.filter(([url]) => url.endsWith('/ask'))).toHaveLength(1)
})
it('cancels a pending request and prevents duplicate submission', async () => {
  const f = renderApp('/assistant', (url) =>
    url.endsWith('/ask')
      ? new Promise<Response>(() => {})
      : Promise.resolve(Response.json(fixture(url))),
  )
  send()
  fireEvent.keyDown(question(), { key: 'Enter' })
  expect(await screen.findByText(/Retrieving evidence/)).toBeVisible()
  click('Cancel request')
  expect(await screen.findByText('Request cancelled.')).toBeVisible()
  expect(f.mock.calls.filter((c) => c[0].endsWith('/ask'))).toHaveLength(1)
})
it.each([
  ['ambiguous', 'Ambiguous identifiers'],
  ['insufficient_evidence', 'Insufficient evidence'],
])('displays %s', async (status, title) => {
  renderApp('/assistant', (url) =>
    Promise.resolve(Response.json(url.endsWith('/ask') ? { ...answer, status } : fixture(url))),
  )
  send()
  expect(await screen.findByText(title)).toBeVisible()
})
it('shows errors with explicit retry', async () => {
  renderApp('/assistant', (url) =>
    Promise.resolve(
      url.endsWith('/ask')
        ? Response.json({ detail: 'gemini_rate_limited' }, { status: 503 })
        : Response.json(fixture(url)),
    ),
  )
  send()
  expect(await screen.findByText(/rate limit/)).toBeVisible()
  expect(screen.getByText('Retry')).toBeVisible()
})
it('retains successful retrievals after a partial failure', async () => {
  let n = 0
  renderApp('/retrieval-lab', (url) =>
    Promise.resolve(
      url.endsWith('/retrieve') && ++n === 2
        ? Response.json({ detail: 'invalid_request' }, { status: 422 })
        : Response.json(fixture(url)),
    ),
  )
  fireEvent.change(await screen.findByRole('textbox', { name: 'Question' }), {
    target: { value: 'test' },
  })
  fireEvent.click(await screen.findByRole('button', { name: 'Compare all four' }))
  expect(await screen.findByText(/Check the question/)).toBeVisible()
  expect(await screen.findByText('Fixture evidence')).toBeVisible()
})
it('selects a graph node and filters by predicate', async () => {
  renderApp('/knowledge-graph')
  fireEvent.click(await screen.findByText('A · Base'))
  expect(screen.getByText('Supporting evidence')).toBeVisible()
  fireEvent.change(screen.getByLabelText('Relationship type'), {
    target: { value: 'SUPPORTS_RELAY' },
  })
  expect(screen.getByText(/2 nodes · 1 edges/)).toBeVisible()
})

it.each(['unavailable', 'denied'])(
  'expands in place and exits with Escape when fullscreen is %s',
  async (mode) => {
    const fetch = renderApp('/knowledge-graph')
    fireEvent.click(await screen.findByText('A · Base'))
    const workspace = screen
      .getByRole('img', { name: /Directed graph/ })
      .closest('.graph-workspace')!
    Object.defineProperty(workspace, 'requestFullscreen', {
      value: mode === 'denied' ? vi.fn().mockRejectedValue(new Error('Denied')) : undefined,
    })
    const cy = graphInstances.at(-1)!
    cy.viewport({ zoom: 1.5, pan: { x: 11, y: 17 } })
    click('Hide details')
    expect(screen.queryByText('Supporting evidence')).not.toBeVisible()
    click('Show details')
    expect(screen.getByText('Supporting evidence')).toBeVisible()
    click('Full Screen')
    expect(workspace).toHaveClass('expanded')
    click('Show details')
    expect(screen.getByText('Supporting evidence')).toBeVisible()
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(workspace).not.toHaveClass('expanded')
    expect(cy.zoom()).toBe(1.5)
    expect(cy.pan()).toEqual({ x: 11, y: 17 })
    expect(graphInstances.at(-1)).toBe(cy)
    expect(fetch.mock.calls.filter(([url]) => url.includes('/graph?'))).toHaveLength(1)
  },
)

it('synchronizes browser fullscreen changes and exits on request', async () => {
  renderApp('/knowledge-graph')
  const button = await screen.findByRole('button', { name: 'Full Screen' })
  const workspace = button.closest('.graph-workspace')!
  const fullscreen = (element: Element | null) => {
    Object.defineProperty(document, 'fullscreenElement', { configurable: true, value: element })
    fireEvent(document, new Event('fullscreenchange'))
  }
  const request = vi.fn(async () => fullscreen(workspace))
  const exit = vi.fn(async () => fullscreen(null))
  Object.defineProperty(workspace, 'requestFullscreen', { value: request })
  Object.defineProperty(document, 'exitFullscreen', { configurable: true, value: exit })
  try {
    fireEvent.click(button)
    expect(request).toHaveBeenCalledOnce()
    fullscreen(null)
    expect(button).toHaveAccessibleName('Full Screen')
    fireEvent.click(button)
    click('Exit Full Screen')
    expect(exit).toHaveBeenCalledOnce()
    expect(workspace).not.toHaveClass('expanded')
  } finally {
    Reflect.deleteProperty(document, 'fullscreenElement')
    Reflect.deleteProperty(document, 'exitFullscreen')
  }
})

it('fits the resized canvas only when its dimensions change and retains selection across themes', async () => {
  renderApp('/knowledge-graph')
  let resize!: () => void
  vi.stubGlobal(
    'ResizeObserver',
    class {
      constructor(callback: () => void) {
        resize = callback
      }
      observe() {}
      disconnect() {}
    },
  )
  fireEvent.click(await screen.findByText('A · Base'))
  const host = screen.getByRole('img', { name: /Directed graph/ })
  const cy = graphInstances.at(-1)!
  const fit = vi.spyOn(cy, 'fit')
  Object.defineProperties(host, { clientWidth: { value: 850 }, clientHeight: { value: 600 } })
  resize()
  resize()
  expect(fit).toHaveBeenCalledOnce()
  click('Fit graph')
  expect(fit).toHaveBeenCalledTimes(2)
  await act(async () => click('Dark mode'))
  expect(cy.getElementById('A').hasClass('current')).toBe(true)
  expect(graphInstances.at(-1)).toBe(cy)
  click('Light mode')
})
