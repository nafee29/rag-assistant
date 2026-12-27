export type Version = {
  id: string;
  number: number;
  filename: string;
  status: "queued" | "parsing" | "embedding" | "ready" | "failed";
  error: string | null;
  page_count: number | null;
  is_active: boolean;
  effective_from: string | null;
};

export type Doc = {
  id: string;
  title: string;
  visibility: "private" | "shared" | "demo";
  can_edit: boolean;
  versions: Version[];
};

export type Person = { email: string; role: "guest" | "member" | "admin" };

export type Box = { page: number; x0: number; y0: number; x1: number; y1: number };

export type Citation = {
  number: number;
  version_id: string;
  title: string;
  version: number;
  is_current: boolean;
  heading_path: string;
  page: number;
  boxes: Box[];
  text: string;
};

export type ChatEvent =
  | { type: "start"; conversation_id: string }
  | { type: "token"; text: string }
  | {
      type: "done";
      text: string;
      model: string | null;
      refused: boolean;
      warning: string | null;
      citations: Citation[];
    }
  | { type: "error"; message: string };

async function check(response: Response): Promise<Response> {
  if (response.ok) return response;
  // The session ended, so go back to the sign-in page.
  if (response.status === 401) window.location.assign("/");
  const body = await response.json().catch(() => null);
  const detail = typeof body?.detail === "string" ? body.detail : "Something went wrong.";
  throw new Error(detail);
}

export async function listDocuments(): Promise<Doc[]> {
  return (await check(await fetch("/api/documents"))).json();
}

export async function uploadDocument(
  file: File,
  documentId?: string,
  shared = false,
): Promise<{ document: Doc; duplicate: boolean }> {
  const form = new FormData();
  form.set("file", file);
  if (documentId) form.set("document_id", documentId);
  if (shared) form.set("shared", "true");
  return (await check(await fetch("/api/documents", { method: "POST", body: form }))).json();
}

export async function deleteDocument(id: string): Promise<void> {
  await check(await fetch(`/api/documents/${id}`, { method: "DELETE" }));
}

export async function setEffectiveDate(versionId: string, date: string | null): Promise<void> {
  await check(
    await fetch(`/api/versions/${versionId}`, {
      method: "PATCH",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ effective_from: date }),
    }),
  );
}

export const fileUrl = (versionId: string) => `/api/versions/${versionId}/file`;

export async function* ask(
  question: string,
  conversationId: string | null,
): AsyncGenerator<ChatEvent> {
  const response = await check(
    await fetch("/api/chat", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ question, conversation_id: conversationId }),
    }),
  );
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const events = buffer.split("\n\n");
    buffer = events.pop() ?? "";
    for (const event of events) {
      const match = event.match(/^event: (\w+)\ndata: (.*)$/s);
      if (match) yield { type: match[1], ...JSON.parse(match[2]!) } as ChatEvent;
    }
  }
}
