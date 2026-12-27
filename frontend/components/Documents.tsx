"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  deleteDocument,
  listDocuments,
  setEffectiveDate,
  setSharing,
  shareRequests,
  uploadDocument,
  type Doc,
  type Person,
  type Version,
} from "@/lib/api";
import { authClient } from "@/lib/auth-client";

const STATUS: Record<Version["status"], string> = {
  queued: "Waiting",
  parsing: "Reading the PDF",
  embedding: "Making it searchable",
  ready: "Ready",
  failed: "Failed",
};

const isWorking = (v: Version) => v.status !== "ready" && v.status !== "failed";

export function Documents({ person }: { person: Person }) {
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [share, setShare] = useState(false);
  const [waiting, setWaiting] = useState(0);
  const picker = useRef<HTMLInputElement>(null);
  const target = useRef<string | undefined>(undefined);

  const refresh = useCallback(async () => {
    try {
      setDocs(await listDocuments());
      if (person.role === "admin") setWaiting((await shareRequests()).length);
    } catch {
      setNotice("Can't reach the server.");
    }
  }, [person.role]);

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
        const { duplicate, document } = await uploadDocument(file, target.current, share);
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

  async function changeSharing(doc: Doc, shared: boolean) {
    const question =
      person.role === "admin"
        ? `Share "${doc.title}" with everyone who has an account?`
        : `Ask an admin to share "${doc.title}" with everyone who has an account? The admin will read it first.`;
    if (shared && !window.confirm(question)) return;
    try {
      await setSharing(doc.id, shared);
    } catch (error) {
      setNotice((error as Error).message);
    }
    await refresh();
  }

  async function leave() {
    await authClient.signOut();
    window.location.assign("/");
  }

  const guest = person.role === "guest";
  return (
    <aside className="flex max-h-[35dvh] w-full shrink-0 flex-col border-b border-line bg-white md:max-h-none md:w-72 md:border-r md:border-b-0">
      <div className="flex items-center justify-between p-4">
        <h2 className="font-semibold">Documents</h2>
        {!guest && (
          <button
            onClick={() => pick()}
            className="rounded-md bg-brand px-3 py-1.5 text-sm font-medium text-white hover:bg-brand/90"
          >
            Upload PDF
          </button>
        )}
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
      {person.role === "admin" && (
        <label className="mx-4 mb-3 flex items-center gap-2 text-sm">
          <input type="checkbox" checked={share} onChange={(e) => setShare(e.target.checked)} />
          Share new uploads with everyone
        </label>
      )}
      {notice && (
        <p role="status" className="mx-4 mb-3 text-sm text-warn">
          {notice}
        </p>
      )}
      <ul className="min-h-0 flex-1 overflow-y-auto">
        {docs?.length === 0 && (
          <li className="px-4 text-sm text-muted">
            {guest
              ? "The demo documents are not loaded yet."
              : "Upload a PDF to start asking questions."}
          </li>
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
                {doc.visibility === "shared" && "Shared · "}
                {doc.share_requested && "Waiting for an admin · "}Version {latest.number} · {latest.error ?? STATUS[latest.status]}
                {latest.status === "ready" &&
                  ` · ${latest.page_count} ${latest.page_count === 1 ? "page" : "pages"}`}
              </p>
              <Versions
                doc={doc}
                canDate={doc.can_edit && (doc.visibility !== "shared" || person.role === "admin")}
                onChange={refresh} onError={setNotice} />
              {doc.can_edit && (
                <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-brand">
                  {(doc.visibility !== "shared" || person.role === "admin") && (
                    <button className="hover:underline" onClick={() => pick(doc.id)}>
                      Add new version
                    </button>
                  )}
                  {doc.visibility !== "demo" && (
                    <button
                      className="hover:underline"
                      onClick={() =>
                        changeSharing(doc, doc.visibility === "private" && !doc.share_requested)
                      }
                    >
                      {doc.share_requested
                        ? "Withdraw request"
                        : doc.visibility === "shared"
                          ? "Stop sharing"
                          : "Share"}
                    </button>
                  )}
                  <button className="hover:underline" onClick={() => remove(doc)}>
                    Delete
                  </button>
                </div>
              )}
            </li>
          );
        })}
      </ul>
      <div className="flex items-center justify-between gap-3 border-t border-line px-4 py-3 text-sm">
        <span className="truncate text-muted" title={guest ? undefined : person.email}>
          {guest ? "Demo visitor" : person.email}
        </span>
        {person.role === "admin" && (
          <a href="/admin" className="shrink-0 text-brand hover:underline">
            Admin{waiting > 0 && ` (${waiting})`}
          </a>
        )}
        <button onClick={leave} className="shrink-0 text-brand hover:underline">
          {guest ? "Leave demo" : "Sign out"}
        </button>
      </div>
    </aside>
  );
}

/** When each version applied. Questions about the past use these dates. */
function Versions({
  doc,
  canDate,
  onChange,
  onError,
}: {
  doc: Doc;
  canDate: boolean;
  onChange: () => Promise<void>;
  onError: (message: string) => void;
}) {
  const ready = doc.versions.filter((v) => v.status === "ready");
  if (ready.length === 0) return null;
  return (
    <details className="mt-1 text-xs text-muted">
      <summary className="cursor-pointer hover:text-brand">
        {ready.length === 1 ? "Date" : `${ready.length} versions`}
      </summary>
      <ul className="mt-1 space-y-1">
        {ready.map((v) => (
          <li key={v.id} className="flex items-center justify-between gap-2">
            <span>Version {v.number} applies from</span>
            {canDate ? (
              <input
                type="date"
                aria-label={`Date version ${v.number} applies from`}
                defaultValue={v.effective_from ?? ""}
                // Saved on leaving the field, because typing a year passes through wrong ones.
                onBlur={(e) => {
                  const date = e.target.value || null;
                  if (date === v.effective_from) return;
                  setEffectiveDate(v.id, date).then(onChange, (error: Error) =>
                    onError(error.message),
                  );
                }}
                className="rounded border border-line px-1"
              />
            ) : (
              <span>{v.effective_from ?? "unknown"}</span>
            )}
          </li>
        ))}
      </ul>
    </details>
  );
}
