"use client";

import { useEffect, useState } from "react";
import { getUsage, type Usage } from "@/lib/api";
import { dollars, modelName, seconds, STEPS } from "@/lib/trace";

const PURPOSES: Record<string, string> = {
  answer: "Writing answers",
  rewrite: "Understanding follow-ups",
  embed_query: "Searching",
  embed: "Reading uploads",
};
const OUTCOMES = {
  answered: "Answered",
  not_found: "Not in the documents",
  failed: "Failed",
  stopped: "Stopped early",
};

export function UsageReport() {
  const [days, setDays] = useState(7);
  const [usage, setUsage] = useState<Usage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    getUsage(days).then(
      (u) => current && (setUsage(u), setError(null)),
      (e: Error) => current && setError(e.message),
    );
    return () => {
      current = false;
    };
  }, [days]);

  if (error) return <p className="text-warn">{error}</p>;
  if (!usage) return <p className="text-muted">Loading…</p>;
  const t = usage.totals;
  return (
    <section className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-semibold">Usage and cost</h2>
        <div role="group" aria-label="Period" className="flex gap-1 text-sm">
          {[7, 30, 90].map((n) => (
            <button
              key={n}
              aria-pressed={n === days}
              onClick={() => setDays(n)}
              className="rounded-md px-3 py-1 text-brand aria-pressed:bg-brand-soft aria-pressed:font-medium"
            >
              {n} days
            </button>
          ))}
        </div>
      </div>

      <dl className="grid grid-cols-2 gap-x-6 gap-y-5 sm:grid-cols-4">
        <Figure name="Questions" value={t.questions.toLocaleString("en")} />
        <Figure name="Cost at paid prices" value={dollars(t.cost_usd)} />
        <Figure name="Usual wait for the first word" value={seconds(t.first_word_ms)} />
        <Figure name="Usual time for a full answer" value={seconds(t.total_ms)} />
        <Figure name="Not in the documents" value={String(t.not_found)} />
        <Figure name="Failed" value={String(t.failed)} />
        <Figure name="Shown with a warning" value={String(t.warned)} />
      </dl>
      <p className="text-sm text-muted">
        On the free tier nothing is charged. The cost shows what the same use would cost on a paid
        plan.
        {t.unpriced_calls > 0 && ` ${t.unpriced_calls} calls have no known price and are left out.`}
      </p>

      <div className="grid gap-8 sm:grid-cols-2">
        <Bars title="Questions per day" days={usage.days} value={(d) => d.questions} show={String} />
        <Bars title="Cost per day" days={usage.days} value={(d) => d.cost_usd} show={dollars} />
      </div>

      <Table
        title="Where the time goes"
        head={["Step", "Usual time", "Slowest 5%"]}
        rows={Object.keys(STEPS).flatMap((name) => {
          const step = usage.steps.find((s) => s.name === name);
          return step ? [[STEPS[name]!, seconds(step.median_ms), seconds(step.slow_ms)]] : [];
        })}
      />
      <Table
        title="Where the money goes"
        head={["Model", "Used for", "Calls", "Tokens in / out", "Cost"]}
        rows={usage.models.map((m) => [
          modelName(m.model),
          PURPOSES[m.purpose] ?? m.purpose,
          m.calls.toLocaleString("en"),
          `${m.input_tokens.toLocaleString("en")} / ${m.output_tokens.toLocaleString("en")}`,
          m.cost_usd === null ? "Unknown" : dollars(m.cost_usd),
        ])}
      />
      <Table
        title="Latest questions"
        note="What people asked is private, so it is not shown here."
        head={["Asked", "Result", "Model", "First word", "Total", "Cost"]}
        rows={usage.recent.map(({ asked_at, trace }) => [
          new Date(asked_at).toLocaleString("en", { dateStyle: "medium", timeStyle: "short" }),
          OUTCOMES[trace.outcome],
          modelName(trace.steps.find((s) => s.name === "write")?.model ?? "–"),
          seconds(trace.first_word_ms),
          seconds(trace.total_ms),
          dollars(trace.cost_usd),
        ])}
      />
    </section>
  );
}

function Figure({ name, value }: { name: string; value: string }) {
  return (
    <div>
      <dt className="text-sm text-muted">{name}</dt>
      <dd className="text-2xl font-semibold">{value}</dd>
    </div>
  );
}

const shortDay = (day: string) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString("en", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });

function Bars({
  title,
  days,
  value,
  show,
}: {
  title: string;
  days: Usage["days"];
  value: (day: Usage["days"][number]) => number;
  show: (value: number) => string;
}) {
  const [at, setAt] = useState<number | null>(null);
  const highest = Math.max(...days.map(value));
  const picked = at === null ? null : days[at];
  return (
    <figure>
      <figcaption className="flex justify-between text-sm">
        <span className="font-medium">{title}</span>
        <span className="text-muted tabular-nums" aria-hidden>
          {picked ? `${shortDay(picked.day)}: ${show(value(picked))}` : `Most: ${show(highest)}`}
        </span>
      </figcaption>
      <ul className="mt-2 flex h-28 border-b border-line" onMouseLeave={() => setAt(null)}>
        {days.map((d, i) => (
          // The whole column reacts to the mouse, because a low bar is hard to hit.
          <li
            key={d.day}
            onMouseEnter={() => setAt(i)}
            className="flex min-w-0 flex-1 items-end justify-center px-px hover:bg-brand-soft"
          >
            <span className="sr-only">{`${shortDay(d.day)}: ${show(value(d))}`}</span>
            {value(d) > 0 && (
              <div
                className="min-h-0.5 w-full max-w-6 rounded-t bg-brand"
                style={{ height: `${(value(d) / highest) * 100}%` }}
              />
            )}
          </li>
        ))}
      </ul>
      <div className="mt-1 flex justify-between text-xs text-muted" aria-hidden>
        <span>{shortDay(days[0]!.day)}</span>
        <span>{shortDay(days.at(-1)!.day)}</span>
      </div>
    </figure>
  );
}

function Table({
  title,
  note,
  head,
  rows,
}: {
  title: string;
  note?: string;
  head: string[];
  rows: string[][];
}) {
  return (
    <div className="overflow-x-auto">
      <h3 className="text-sm font-medium">{title}</h3>
      {note && <p className="text-sm text-muted">{note}</p>}
      {rows.length === 0 ? (
        <p className="mt-1 text-sm text-muted">Nothing yet.</p>
      ) : (
        <table className="mt-2 w-full text-sm">
          <thead>
            <tr className="border-b border-line text-left text-muted">
              {head.map((h) => (
                <th key={h} className="py-1.5 pr-4 font-normal">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i} className="border-b border-line">
                {row.map((cell, j) => (
                  <td key={j} className="py-1.5 pr-4 whitespace-nowrap tabular-nums">
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
