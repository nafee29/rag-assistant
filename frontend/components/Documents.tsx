"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { deleteDocument, listDocuments, uploadDocument, type Doc, type Version } from "@/lib/api";

const STATUS: Record<Version["status"], string> = {
  queued: "Waiting",
  parsing: "Reading the PDF",
  embedding: "Making it searchable",
  ready: "Ready",
  failed: "Failed",
};

const isWorking = (v: Version) => v.status !== "ready" && v.status !== "failed";

export function Documents() {
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const target = useRef<string | undefined>(undefined);

  const refresh = useCallback(async () => {
    try {
      setDocs(await listDocuments());
    } catch {
      setNotice("Can't reach the server.");
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const working = docs?.some((d) => d.versions.some(isWorking)) ?? false;
  useEffect(() => {
    if (!working) return;
    const timer = setInterval(refresh, 2000);
    return () => clearInterval(timer);
  }, [working, refresh]);

  function pick(documentId?: string) {
    target.current = documentId;
    picker.current?.click();
  }

  async function upload(files: File[]) {
    setNotice(null);
    for (const file of files) {
      try {
        const { duplicate, document } = await uploadDocument(file, target.current);
        if (duplicate) setNotice(`You already uploaded this file as "${document.title}".`);
      } catch (error) {
        setNotice(`${file.name}: ${(error as Error).message}`);
      }
      await refresh();
    }
  }

  async function remove(doc: Doc) {
    if (!window.confirm(`Delete "${doc.title}" and all its versions?`)) return;
    try {
      await deleteDocument(doc.id);
    } catch (error) {
      setNotice((error as Error).message);
    }
    await refresh();
  }

  return (
    <aside className="flex max-h-[35dvh] w-full shrink-0 flex-col border-b border-line bg-white md:max-h-none md:w-72 md:border-r md:border-b-0">
      <div className="flex items-center justify-between p-4">
        <h2 className="font-semibold">Documents</h2>
        <button
          onClick={() => pick()}
          className="rounded-md bg-brand px-3 py-1.5 text-sm font-medium text-white hover:bg-brand/90"
        >
          Upload PDF
        </button>
        <input
          ref={picker}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          hidden
          onChange={(e) => {
            const files = Array.from(e.target.files ?? []);
            e.target.value = "";
            void upload(target.current ? files.slice(0, 1) : files);
          }}
        />
      </div>
      {notice && (
        <p role="status" className="mx-4 mb-3 text-sm text-warn">
          {notice}
        </p>
      )}
      <ul className="min-h-0 flex-1 overflow-y-auto">
        {docs?.length === 0 && (
          <li className="px-4 text-sm text-muted">Upload a PDF to start asking questions.</li>
        )}
        {docs?.map((doc) => {
          const latest = doc.versions.at(-1);
          if (!latest) return null;
          return (
            <li key={doc.id} className="group border-t border-line px-4 py-3">
              <p className="truncate text-sm font-medium" title={doc.title}>
                {doc.title}
              </p>
              <p className={`text-xs ${latest.status === "failed" ? "text-warn" : "text-muted"}`}>
                Version {latest.number} · {latest.error ?? STATUS[latest.status]}
                {latest.status === "ready" &&
                  ` · ${latest.page_count} ${latest.page_count === 1 ? "page" : "pages"}`}
              </p>
              <div className="mt-1 flex gap-3 text-xs text-brand">
                <button className="hover:underline" onClick={() => pick(doc.id)}>
                  Add new version
                </button>
                <button className="hover:underline" onClick={() => remove(doc)}>
                  Delete
                </button>
              </div>
            </li>
          );
        })}
      </ul>
    </aside>
  );
}
