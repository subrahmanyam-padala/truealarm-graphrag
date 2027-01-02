import { lazy, Suspense, useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes, useLocation } from 'react-router-dom'
import {
  MessageSquareText,
  Network,
  FlaskConical,
  Files,
  ChartNoAxesCombined,
  PanelLeftClose,
  PanelLeftOpen,
  Moon,
  Sun,
  Menu,
  X,
  RefreshCw,
  Activity,
  Waypoints,
} from 'lucide-react'
import * as Dialog from '@radix-ui/react-dialog'
import { Button } from '../components/ui/button'
import { useHealth, useDocument } from '../api/client'
import Assistant from '../features/Assistant'
const Graph = lazy(() => import('../features/Graph'))
const Lab = lazy(() => import('../features/Lab'))
const Documents = lazy(() => import('../features/Documents'))
const Overview = lazy(() => import('../features/Overview'))
const routes = [
  ['assistant', 'AI Assistant', MessageSquareText],
  ['knowledge-graph', 'Knowledge Graph', Network],
  ['retrieval-lab', 'Retrieval Lab', FlaskConical],
  ['documents', 'Document Explorer', Files],
  ['overview', 'System Overview', ChartNoAxesCombined],
] as const
export default function App() {
  const [dark, setDark] = useState(() => localStorage.getItem('theme') === 'dark')
  const [collapsed, setCollapsed] = useState(false)
  const [drawer, setDrawer] = useState(false)
  const { pathname } = useLocation()
  const health = useHealth()
  const doc = useDocument()
  const state = health.isError
    ? 'Offline'
    : health.isPending
      ? 'Checking'
      : health.data?.qa_ready
        ? 'Online'
        : health.data?.retrieval_ready
          ? 'Retrieval only'
          : 'Limited'
  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    localStorage.setItem('theme', dark ? 'dark' : 'light')
  }, [dark])
  const title = routes.find(([p]) => '/' + p === pathname)?.[1] || 'AI Assistant'
  useEffect(() => {
    document.title = title + ' · TrueAlarm GraphRAG'
  }, [title])
  const nav = (
    <>
      <div className="brand">
        <span>
          <Waypoints size={25} />
        </span>
        <div>
          TrueAlarm<small>GraphRAG</small>
        </div>
      </div>
      <nav aria-label="Workspace">
        <small>Workspace</small>
        {routes.map(([path, name, Icon]) => (
          <NavLink
            to={'/' + path}
            key={path}
            title={name}
            aria-label={name}
            onClick={() => setDrawer(false)}
          >
            <Icon size={19} />
            <span>{name}</span>
          </NavLink>
        ))}
      </nav>
      <div className="side-info">
        <div>
          <Activity size={17} />
          <span>Backend</span>
          <strong className={state === 'Online' ? '' : 'limited'}>{state}</strong>
        </div>
        <small>{health.data?.gemini_model || 'Model unavailable'}</small>
      </div>
    </>
  )
  return (
    <div className={'shell' + (collapsed ? ' collapsed' : '')}>
      <aside className="sidebar">{nav}</aside>
      <div className="workspace">
        <header>
          <Button
            className="desktop"
            variant="icon"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={() => setCollapsed(!collapsed)}
          >
            {collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}
          </Button>
          <Dialog.Root open={drawer} onOpenChange={setDrawer}>
            <Dialog.Trigger asChild>
              <Button variant="icon" className="mobile" aria-label="Open navigation">
                <Menu />
              </Button>
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="overlay" />
              <Dialog.Content className="drawer">
                <Dialog.Title className="sr-only">Navigation</Dialog.Title>
                <Dialog.Description className="sr-only">Choose a workspace view</Dialog.Description>
                <Dialog.Close asChild>
                  <Button variant="icon" aria-label="Close navigation">
                    <X />
                  </Button>
                </Dialog.Close>
                {nav}
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
          <h1>{title}</h1>
          <div className="spacer" />
          <span
            className={
              'status ' + (state === 'Online' ? 'good' : state === 'Offline' ? 'bad' : 'warn')
            }
            role="status"
          >
            <i />
            {state}
          </span>
          <Button
            variant="icon"
            aria-label="Refresh status"
            onClick={() => {
              health.refetch()
              doc.refetch()
            }}
          >
            <RefreshCw size={17} />
          </Button>
          <Button
            variant="icon"
            aria-label={dark ? 'Light mode' : 'Dark mode'}
            onClick={() => setDark(!dark)}
          >
            {dark ? <Sun /> : <Moon />}
          </Button>
        </header>
        <main>
          {pathname === '/assistant' && health.isError && (
            <p role="alert">Backend unavailable. Check the local API and refresh status.</p>
          )}
          <div hidden={pathname !== '/assistant'} className="chat-wrap">
            <Assistant />
          </div>
          <Suspense fallback={<p role="status">Loading workspace…</p>}>
            <Routes>
              <Route path="/assistant" element={null} />
              <Route path="/knowledge-graph" element={<Graph />} />
              <Route path="/retrieval-lab" element={<Lab />} />
              <Route path="/documents" element={<Documents />} />
              <Route path="/overview" element={<Overview />} />
              <Route path="*" element={<Navigate to="/assistant" replace />} />
            </Routes>
          </Suspense>
        </main>
      </div>
    </div>
  )
}
