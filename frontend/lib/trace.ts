import type { Trace } from "@/lib/api";

export const STEPS: Record<string, string> = {
  rewrite: "Work out what a follow-up means",
  understand: "Turn the question into numbers",
  search: "Search the passages",
  rerank: "Put the best ones first",
  write: "Write the answer",
};

export const seconds = (ms: number | null) => (ms === null ? "–" : `${(ms / 1000).toFixed(1)} s`);

/** Small amounts need more digits: $0.0004 would read as $0.00. */
export const dollars = (amount: number) =>
  `$${amount.toFixed(amount === 0 || amount >= 0.1 ? 2 : 4)}`;

export const modelName = (model: string) => model.split("/").at(-1)!;

export const slowest = (trace: Trace) => Math.max(1, ...trace.steps.map((s) => s.ms));
