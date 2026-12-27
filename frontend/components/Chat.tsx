"use client";

import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { HowAnswered } from "@/components/HowAnswered";
import { Logo } from "@/components/Logo";
import { ask, type Citation, type Trace } from "@/lib/api";

type Message = {
  id: number;
  role: "user" | "assistant";
  text: string;
  citations: Citation[];
  warning?: string | null;
  trace?: Trace | null;
  state: "streaming" | "done" | "error";
};

export function Chat({ onOpenSource }: { onOpenSource: (citation: Citation) => void }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const conversation = useRef<string | null>(null);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  async function send() {
    const question = draft.trim();
    if (!question || busy) return;
    setDraft("");
    setBusy(true);
    const id = Date.now();
    const update = (change: (m: Message) => Partial<Message>) =>
      setMessages((all) => all.map((m) => (m.id === id ? { ...m, ...change(m) } : m)));
    setMessages((all) => [
      ...all,
      { id: id - 1, role: "user", text: question, citations: [], state: "done" },
      { id, role: "assistant", text: "", citations: [], state: "streaming" },
    ]);
    let finished = false;
    try {
      for await (const event of ask(question, conversation.current)) {
        if (event.type === "start") conversation.current = event.conversation_id;
        if (event.type === "token") update((m) => ({ text: m.text + event.text }));
        if (event.type === "done") {
          finished = true;
          const { text, citations, warning, trace } = event;
          update(() => ({ text, citations, warning, trace, state: "done" }));
        }
        if (event.type === "error") throw new Error(event.message);
      }
      if (!finished) throw new Error("The connection was lost. Please try again.");
    } catch (error) {
      update(() => ({ text: (error as Error).message, state: "error" }));
    } finally {
      setBusy(false);
    }
  }

  function startOver() {
    conversation.current = null;
    setMessages([]);
  }

  return (
    <div className="flex h-full flex-col">
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-line px-6">
        <h1 className="flex items-center gap-2 font-semibold">
          <Logo className="size-8" />
          Ask your documents
        </h1>
        {messages.length > 0 && (
          <button
            onClick={startOver}
            disabled={busy}
            className="text-sm text-brand hover:underline disabled:opacity-50"
          >
            New chat
          </button>
        )}
      </header>
      <div className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto max-w-2xl space-y-6 px-6 py-8" aria-live="polite">
          {messages.length === 0 && (
            <p className="text-muted">
              Ask a question about your PDFs. Every answer shows the passages it came from, and
              selecting one opens that exact spot in the file.
            </p>
          )}
          {messages.map((m) =>
            m.role === "user" ? (
              <p
                key={m.id}
                className="ml-auto w-fit max-w-[85%] rounded-lg bg-brand-soft px-4 py-2 whitespace-pre-wrap"
              >
                {m.text}
              </p>
            ) : (
              <Answer key={m.id} message={m} onOpenSource={onOpenSource} />
            ),
          )}
          <div ref={end} />
        </div>
      </div>
      <form
        className="mx-auto flex w-full max-w-2xl gap-2 px-6 pb-6"
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
      >
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          maxLength={2000}
          aria-label="Your question"
          placeholder="Ask a question"
          className="min-w-0 flex-1 rounded-md border border-line bg-white px-4 py-2.5"
        />
        <button
          disabled={busy || !draft.trim()}
          className="rounded-md bg-brand px-5 font-medium text-white hover:bg-brand/90 disabled:opacity-40"
        >
          Ask
        </button>
      </form>
    </div>
  );
}

function Answer({
  message,
  onOpenSource,
}: {
  message: Message;
  onOpenSource: (citation: Citation) => void;
}) {
  if (message.state === "error") return <p className="text-warn">{message.text}</p>;
  if (!message.text) return <p className="animate-pulse text-muted">Searching your documents…</p>;

  // [2] becomes a link, so the Markdown renderer can turn it into a button.
  const text = message.text.replace(/\[(\d+)\](?!\()/g, "[$1](#source-$1)");
  return (
    <div>
      <div className="answer leading-relaxed">
        <Markdown
          remarkPlugins={[remarkGfm]}
          // A document could trick the model into writing a tracking image or a bad link.
          disallowedElements={["img"]}
          components={{
            a: ({ href, children }) => {
              const number = Number(href?.match(/^#source-(\d+)$/)?.[1]);
              const citation = message.citations.find((c) => c.number === number);
              if (!citation) return <span>{number ? `[${number}]` : children}</span>;
              return (
                <button
                  onClick={() => onOpenSource(citation)}
                  aria-label={`Open source ${number}: ${citation.title}, page ${citation.page}`}
                  className="mx-0.5 rounded bg-brand-soft px-1.5 text-xs font-semibold text-brand hover:bg-brand hover:text-white"
                >
                  {number}
                </button>
              );
            },
          }}
        >
          {text}
        </Markdown>
      </div>
      {message.warning && <p className="mt-3 text-sm text-warn">{message.warning}</p>}
      {message.citations.length > 0 && (
        <ul className="mt-4 space-y-1.5 border-t border-line pt-3 text-sm">
          {message.citations.map((c) => (
            <li key={c.number}>
              <button
                onClick={() => onOpenSource(c)}
                className="text-left text-muted hover:text-brand hover:underline"
              >
                <span className="font-semibold text-brand">{c.number}</span> {c.title}, version{" "}
                {c.version}{!c.is_current && " (replaced)"}, page {c.page}
                {c.heading_path && `: ${c.heading_path}`}
              </button>
            </li>
          ))}
        </ul>
      )}
      {message.trace && <HowAnswered trace={message.trace} />}
    </div>
  );
}
