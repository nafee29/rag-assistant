"use client";

import { useEffect, useRef, useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";
import { fileUrl, type Citation } from "@/lib/api";

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

/** The cited page, with the cited passage highlighted. */
export default function PdfPanel({ source, onClose }: { source: Citation; onClose: () => void }) {
  const [page, setPage] = useState(source.page);
  const [pages, setPages] = useState(0);
  const [width, setWidth] = useState(0);
  const frame = useRef<HTMLDivElement>(null);
  const mark = useRef<HTMLDivElement>(null);

  useEffect(() => setPage(source.page), [source]);

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry?.contentRect.width ?? 0));
    if (frame.current) observer.observe(frame.current);
    return () => observer.disconnect();
  }, []);

  const boxes = source.boxes.filter((b) => b.page === page);

  return (
    <section
      aria-label={`Source: ${source.title}`}
      className="fixed inset-0 z-10 flex flex-col border-line bg-paper md:static md:w-[44%] md:max-w-3xl md:border-l"
    >
      <header className="flex h-14 shrink-0 items-center gap-3 border-b border-line bg-white px-4">
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold">{source.title}</p>
          <p className="text-xs text-muted">
            Version {source.version} · page {page}
            {pages > 0 && ` of ${pages}`}
          </p>
        </div>
        <button
          className="text-sm text-brand hover:underline disabled:opacity-40"
          disabled={page <= 1}
          onClick={() => setPage(page - 1)}
        >
          Previous
        </button>
        <button
          className="text-sm text-brand hover:underline disabled:opacity-40"
          disabled={page >= pages}
          onClick={() => setPage(page + 1)}
        >
          Next
        </button>
        <button className="text-sm font-medium hover:underline" onClick={onClose}>
          Close
        </button>
      </header>
      <div className="min-h-0 flex-1 overflow-y-auto p-4">
        <div ref={frame}>
          <Document
            file={fileUrl(source.version_id)}
            onLoadSuccess={(pdf) => setPages(pdf.numPages)}
            loading={<p className="text-sm text-muted">Opening the file…</p>}
            error={<p className="text-sm text-warn">This file could not be opened.</p>}
          >
            {width > 0 && (
              <Page
                pageNumber={page}
                width={width}
                renderTextLayer={false}
                renderAnnotationLayer={false}
                onRenderSuccess={() => mark.current?.scrollIntoView({ block: "center" })}
              >
                {boxes.map((b, i) => (
                  <div
                    key={i}
                    ref={i === 0 ? mark : undefined}
                    className="absolute rounded-sm bg-mark/40 ring-2 ring-mark"
                    style={{
                      left: `${b.x0 * 100}%`,
                      top: `${b.y0 * 100}%`,
                      width: `${(b.x1 - b.x0) * 100}%`,
                      height: `${(b.y1 - b.y0) * 100}%`,
                    }}
                  />
                ))}
              </Page>
            )}
          </Document>
        </div>
      </div>
    </section>
  );
}
