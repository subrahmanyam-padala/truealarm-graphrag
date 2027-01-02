export const citation = {
  document_id: 'doc_fixture',
  evidence_id: 'ev_1',
  page_number: 1,
  table_number: 2,
  row_index: 3,
  source_file: 'fixture.pdf',
}
export const doc = {
  document_id: 'doc_fixture',
  filename: 'fixture.pdf',
  revision: '1',
  page_count: 2,
  tables: 1,
  warnings: [],
  evidence: [{ ...citation, text: 'Fixture evidence', content_type: 'table_row' }],
}
export const health = {
  status: 'healthy',
  qa_ready: true,
  retrieval_ready: true,
  graph_ready: true,
  neo4j: 'connected',
  gemini_model: 'fixture',
  source_ready: true,
  vector_index_ready: true,
  embedding_dimensions: 384,
  embedded_evidence_count: 1,
}
export const answer = {
  answer: 'Fixture answer',
  validation: 'passed',
  status: 'answered',
  retrieval_mode: 'hybrid',
  claims: [{ text: 'Fixture claim', evidence_ids: ['ev_1'] }],
  citations: [citation],
  graph_paths: [],
  warnings: [],
}
export const graph = {
  nodes: ['A', 'B'].map((canonical_id) => ({
    canonical_id,
    category: 'Base',
    entity_type: 'Product',
    original_values: [canonical_id],
    review_required: false,
  })),
  edges: [
    {
      subject: 'A',
      object: 'B',
      predicate: 'SUPPORTS_RELAY',
      fact_id: 'f1',
      evidence_ids: ['ev_1'],
      object_label: 'B',
    },
  ],
}
export const retrieval = {
  query: 'fixture',
  status: 'evidence_found',
  diagnostics: { retrieval_time_ms: 10 },
  evidence: [{ ...doc.evidence[0], ranking: { score: 0.12, cosine: 0.6 } }],
}
export const overview = { nodes: 3, benchmark: [] }
export function fixture(url: string) {
  switch (url.split('?')[0].split('/').pop()) {
    case 'health':
      return health
    case 'document':
      return doc
    case 'ask':
      return answer
    case 'graph':
      return graph
    case 'overview':
      return overview
    case 'retrieve':
      return retrieval
    default:
      throw new Error('Unexpected endpoint')
  }
}
