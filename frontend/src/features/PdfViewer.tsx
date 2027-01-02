import { useEffect, useRef, useState } from 'react'
import { Document, Page, pdfjs } from 'react-pdf'
import { ChevronLeft, ChevronRight, Minus, Plus } from 'lucide-react'
import { apiBase } from '../api/client'
import { Button } from '../components/ui/button'
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString()
const options = { isEvalSupported: false }
export default function Viewer({
  id,
  page,
  pages,
  change,
}: {
  id: string
  page: number
  pages: number
  change: (n: number) => void
}) {
  const [zoom, setZoom] = useState(100)
  const [width, setWidth] = useState(420)
  const pane = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    if (pane.current) observer.observe(pane.current)
    return () => observer.disconnect()
  }, [])
  return (
    <>
      <div className="row wrap pdf-tools">
        <Button
          variant="icon"
          aria-label="Previous page"
          disabled={page <= 1}
          onClick={() => change(page - 1)}
        >
          <ChevronLeft />
        </Button>
        <span>
          Page {page} of {pages}
        </span>
        <Button
          variant="icon"
          aria-label="Next page"
          disabled={page >= pages}
          onClick={() => change(page + 1)}
        >
          <ChevronRight />
        </Button>
        <div className="spacer" />
        <Button
          variant="icon"
          aria-label="Zoom out"
          disabled={zoom <= 75}
          onClick={() => setZoom(zoom - 25)}
        >
          <Minus />
        </Button>
        <span>{zoom}%</span>
        <Button
          variant="icon"
          aria-label="Zoom in"
          disabled={zoom >= 250}
          onClick={() => setZoom(zoom + 25)}
        >
          <Plus />
        </Button>
      </div>
      <div
        className="pdf"
        ref={pane}
        role="region"
        aria-label={'Source PDF page ' + page}
        tabIndex={0}
      >
        <Document
          file={apiBase + '/document/' + encodeURIComponent(id) + '/pdf'}
          options={options}
          loading={<p role="status">Loading verified PDF…</p>}
          error={
            <p role="alert">PDF unavailable. Check the configured source and its integrity.</p>
          }
        >
          <Page
            pageNumber={page}
            width={Math.max(1, width)}
            scale={zoom / 100}
            renderTextLayer={false}
            renderAnnotationLayer={false}
            aria-label={'PDF page ' + page}
          />
        </Document>
      </div>
    </>
  )
}
