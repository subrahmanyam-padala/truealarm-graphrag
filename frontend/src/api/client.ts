import type { components } from './schema'
import { useQuery } from '@tanstack/react-query'
type Schema = components['schemas']
export type Mode = Schema['RetrievalMode']
export type Answer = Schema['AnswerResponse']
export type Citation = Schema['Citation']
export type Source = Schema['SourceRecord']
export type Graph = Schema['Subgraph']
export type Path = Schema['GraphPath']
export type Result = Schema['RetrievalResult']
export type Health = Schema['Health']
export const modes: Mode[] = ['hybrid', 'graph', 'keyword', 'vector']
export const labels: Record<Mode, string> = {
  hybrid: 'Hybrid GraphRAG',
  graph: 'Graph',
  keyword: 'Keyword',
  vector: 'Vector',
}
export const apiBase = import.meta.env.VITE_API_BASE || '/api'
const errors: Record<string, string> = {
  gemini_rate_limited: 'Gemini rate limit reached. Wait before retrying.',
  claim_validation_failed: 'The answer failed evidence validation.',
  gemini_unconfigured: 'Answer generation is unavailable. Check Gemini configuration.',
  graph_unavailable_or_stale: 'The verified graph is unavailable.',
  index_unavailable_or_stale: 'The vector index is unavailable.',
  invalid_sku: 'Enter a valid product SKU.',
  invalid_request: 'Check the question and retrieval settings.',
  pdf_unavailable: 'The source PDF is missing.',
  pdf_integrity_failed: 'The PDF does not match the indexed source.',
  source_unavailable_or_stale: 'Source records are unavailable.',
  gemini_timeout: 'Gemini timed out.',
  gemini_unavailable: 'Gemini is temporarily unavailable.',
}
export async function request<T>(route: string, signal: AbortSignal, body?: object): Promise<T> {
  const timeout = AbortSignal.timeout(route === '/ask' ? 150000 : 30000)
  try {
    const res = await fetch(apiBase + route, {
      signal: AbortSignal.any([signal, timeout]),
      method: body ? 'POST' : 'GET',
      cache: 'no-store',
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
    if (res.status === 502 && !res.headers.get('content-type')?.includes('json'))
      throw new Error('Backend unavailable. Check the local API.')
    const value = await res.json()
    if (!res.ok && !(route === '/health' && res.status === 503 && value.status === 'degraded'))
      throw new Error(
        errors[value.error_code || value.detail] || 'Request failed (HTTP ' + res.status + ').',
      )
    if (!value || typeof value !== 'object' || Array.isArray(value))
      throw new Error('Invalid API response.')
    if (route === '/ask' && (typeof value.answer !== 'string' || typeof value.status !== 'string'))
      throw new Error('Invalid answer response.')
    if (route === '/retrieve' && (!value.diagnostics || typeof value.status !== 'string'))
      throw new Error('Invalid retrieval response.')
    if (route === '/health' && typeof value.qa_ready !== 'boolean')
      throw new Error('Invalid health response.')
    if (route === '/document' && !Array.isArray(value.evidence))
      throw new Error('Invalid document response.')
    if (route === '/overview' && !Array.isArray(value.benchmark))
      throw new Error('Invalid benchmark response.')
    if (route.startsWith('/graph?') && (!Array.isArray(value.nodes) || !Array.isArray(value.edges)))
      throw new Error('Invalid graph response.')
    return value as T
  } catch (e) {
    if (signal.aborted) throw e
    if (timeout.aborted) throw new Error('Request timed out.')
    if (e instanceof TypeError || e instanceof SyntaxError)
      throw new Error('Backend unavailable. Check the local API.')
    throw e
  }
}
export function validate(q: string) {
  if (!q.trim() || q.trim().length > 1000) throw new Error('Enter a question of 1–1000 characters.')
  return q.trim()
}
export function ask(question: string, mode: Mode, signal: AbortSignal) {
  const body: Schema['QuestionRequest'] = { question: validate(question), mode }
  return request<Answer>('/ask', signal, body)
}
export function retrieve(query: string, mode: Mode, top_k: number, signal: AbortSignal) {
  if (!Number.isInteger(top_k) || top_k < 1 || top_k > 100)
    throw new Error('Top K must be between 1 and 100.')
  const body: Schema['RetrievalRequest'] = { query: validate(query), mode, top_k }
  return request<Result>('/retrieve', signal, body)
}
export const useHealth = () =>
  useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => request<Health>('/health', signal),
    refetchInterval: 30000,
  })
export const useDocument = () =>
  useQuery({
    queryKey: ['document'],
    queryFn: ({ signal }) => request<Schema['DocumentView']>('/document', signal),
    staleTime: 60000,
  })
export const useOverview = () =>
  useQuery({
    queryKey: ['overview'],
    queryFn: ({ signal }) => request<Schema['Overview']>('/overview', signal),
  })
export const useGraph = (sku: string) =>
  useQuery({
    queryKey: ['graph', sku],
    queryFn: ({ signal }) =>
      request<Graph>(
        '/graph?node_limit=18&edge_limit=24' + (sku ? '&sku=' + encodeURIComponent(sku) : ''),
        signal,
      ),
  })
export const locationOf = (c: Citation) =>
  [
    'Page ' + c.page_number,
    c.table_number && 'Table ' + c.table_number,
    c.row_index && 'Row ' + c.row_index,
  ]
    .filter(Boolean)
    .join(' · ')
export function matching(c: Citation, s: Source) {
  return (
    c.document_id === s.document_id &&
    c.evidence_id === s.evidence_id &&
    c.source_file === s.source_file &&
    c.page_number === s.page_number &&
    c.table_number === s.table_number &&
    c.row_index === s.row_index
  )
}
