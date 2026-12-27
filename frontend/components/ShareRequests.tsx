"use client";

import { useCallback, useEffect, useState } from "react";
import { fileUrl, setSharing, shareRequests, type ShareRequest } from "@/lib/api";

/** Members ask, an admin looks at the file and decides. */
export function ShareRequests() {
  const [requests, setRequests] = useState<ShareRequest[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(
    () => shareRequests().then(setRequests, (e: Error) => setError(e.message)),
    [],
  );
  useEffect(() => void refresh(), [refresh]);

  async function decide(request: ShareRequest, shared: boolean) {
    setError(null);
    try {
      await setSharing(request.document_id, shared);
    } catch (e) {
      setError((e as Error).message);
    }
    await refresh();
  }

  return (
    <section>
      <h2 className="font-semibold">Requests to share with everyone</h2>
      {error && (
        <p role="alert" className="mt-2 text-sm text-warn">
          {error}
        </p>
      )}
      {requests?.length === 0 && <p className="mt-2 text-sm text-muted">Nothing is waiting.</p>}
      <ul className="mt-2 divide-y divide-line">
        {requests?.map((r) => (
          <li key={r.document_id} className="flex flex-wrap items-center gap-x-6 gap-y-2 py-3">
            <div className="min-w-0 flex-1">
              <p className="truncate font-medium">{r.title}</p>
              <p className="text-sm text-muted">
                From {r.owner_email}. Read before you decide:{" "}
                {r.versions.map((v) => (
                  <a
                    key={v.id}
                    href={fileUrl(v.id)}
                    target="_blank"
                    rel="noreferrer"
                    className="mr-2 text-brand hover:underline"
                  >
                    version {v.number}
                  </a>
                ))}
              </p>
            </div>
            <button
              onClick={() => decide(r, true)}
              className="rounded-md bg-brand px-3 py-1.5 text-sm font-medium text-white hover:bg-brand/90"
            >
              Share with everyone
            </button>
            <button
              onClick={() => decide(r, false)}
              className="text-sm text-brand hover:underline"
            >
              Decline
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
