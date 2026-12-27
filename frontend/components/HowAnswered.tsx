import type { Trace } from "@/lib/api";
import { dollars, modelName, seconds, slowest, STEPS } from "@/lib/trace";

/** The steps behind one answer, with their time and price. */
export function HowAnswered({ trace }: { trace: Trace }) {
  const longest = slowest(trace);
  return (
    <details className="mt-3 text-sm text-muted">
      <summary className="w-fit cursor-pointer hover:text-brand">
        Answered in {seconds(trace.total_ms)}
      </summary>
      <table className="mt-2 w-full">
        <tbody>
          {trace.steps.map((s, i) => (
            <tr key={i} className="align-top">
              <th scope="row" className="py-1 pr-4 text-left font-normal">
                {STEPS[s.name] ?? s.name}
                {s.model && <span className="block text-xs">{modelName(s.model)}</span>}
                {s.failed_models && s.failed_models.length > 0 && (
                  <span className="block text-xs text-warn">
                    {s.failed_models.map(modelName).join(", ")} did not answer
                  </span>
                )}
              </th>
              <td className="w-1/3 py-2.5">
                <div
                  className="h-2 min-w-0.5 rounded-r bg-brand"
                  style={{ width: `${(s.ms / longest) * 100}%` }}
                />
              </td>
              <td className="py-1 pl-4 text-right whitespace-nowrap tabular-nums">
                {seconds(s.ms)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-1">
        First word after {seconds(trace.first_word_ms)}. At paid prices this answer costs{" "}
        {dollars(trace.cost_usd)}.
      </p>
    </details>
  );
}
