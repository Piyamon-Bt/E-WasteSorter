import { Store } from "lucide-react";
import { formatMoney } from "../../content/labels";
import type { BuybackEstimate, Money } from "../../types/api";

/** What one step took off (or added to) the price before it, e.g. "− THB 10 to 20". */
function change(before: Money, after: Money) {
  const a = Math.abs(before.min - after.min);
  const b = Math.abs(before.max - after.max);
  const added = after.max > before.max;
  return {
    added,
    text: `${added ? "+" : "−"} ${formatMoney({ min: Math.min(a, b), max: Math.max(a, b), currency: after.currency })}`,
  };
}

/** The headline price: what a shop would probably pay, with every step of the calculation shown. */
export function BuybackCard({ buyback }: { buyback: BuybackEstimate }) {
  const title = (
    <p className="flex items-center gap-1.5 text-[12px] font-medium tracking-[0.04em] text-muted uppercase">
      <Store aria-hidden className="size-3.5 text-accent" /> Shop buyback
      estimate
    </p>
  );

  if (buyback.status !== "estimated" || !buyback.base || !buyback.final) {
    return (
      <section
        aria-label="Shop buyback estimate"
        className="rounded-lg border border-line bg-white p-5"
      >
        {title}
        <p className="mt-2 text-[19px] font-semibold text-ink">
          {buyback.status === "not_bought"
            ? "A shop would probably not buy it"
            : "No estimate"}
        </p>
        {buyback.gate_reason && (
          <p className="mt-2 text-[15px] text-ink">{buyback.gate_reason}</p>
        )}
        {buyback.notes.map((n) => (
          <p key={n} className="mt-2 text-[14px] text-muted">
            {n}
          </p>
        ))}
      </section>
    );
  }

  return (
    <section
      aria-label="Shop buyback estimate"
      className="rounded-lg border border-line bg-white p-5"
    >
      {title}
      <p className="mt-2 text-[15px] text-ink">
        <span className="text-muted">A shop would probably pay about </span>
        <span className="text-[24px] font-semibold tabular-nums">
          {formatMoney(buyback.final)}
        </span>
      </p>

      <div className="mt-5 flex items-baseline justify-between gap-4">
        <h4 className="text-[14px] font-medium text-ink">
          How this price was worked out
        </h4>
        <span className="text-[12px] text-muted">
          Taken off the price above → price left
        </span>
      </div>
      <ol className="mt-2 divide-y divide-line border-y border-line text-[14px]">
        <li className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-2.5">
          <span className="min-w-0 flex-1">
            <span className="font-medium text-ink">Price in top condition</span>
            <span className="block text-muted">{buyback.base_source}</span>
          </span>
          <span className="text-right">
            <span className="block text-[12px] text-muted">Starting price</span>
            <span className="font-medium text-ink tabular-nums">
              {formatMoney(buyback.base)}
            </span>
          </span>
        </li>
        {buyback.lines.map((line, i) => {
          const step = change(
            i === 0 ? buyback.base! : buyback.lines[i - 1].value_after,
            line.value_after,
          );
          return (
            <li
              key={line.label}
              className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-2.5"
            >
              <span className="min-w-0 flex-1">
                <span className="font-medium text-ink">
                  {line.label}
                  {line.percent !== null && (
                    <span className="tabular-nums"> −{line.percent}%</span>
                  )}
                </span>
                <span className="ml-2 rounded-full border border-line px-2 py-0.5 text-[12px] text-muted">
                  {line.basis === "shop" ? "shop price" : "app estimate"}
                </span>
                <span className="block text-muted">{line.detail}</span>
              </span>
              <span className="text-right tabular-nums">
                <span
                  className={`block font-medium ${step.added ? "text-success" : "text-danger"}`}
                >
                  {step.text}
                </span>
                <span className="text-muted">
                  = {formatMoney(line.value_after)} left
                </span>
              </span>
            </li>
          );
        })}
        {buyback.lines.length === 0 && (
          <li className="py-2.5 text-muted">
            No deductions: nothing recorded lowers the price.
          </li>
        )}
        {buyback.lines.length > 0 && (
          <li className="flex items-baseline justify-between gap-4 py-2.5">
            <span className="font-medium text-ink">Shop buyback estimate</span>
            <span className="font-semibold text-ink tabular-nums">
              {formatMoney(buyback.final)}
            </span>
          </li>
        )}
      </ol>
      {buyback.notes.map((n) => (
        <p key={n} className="mt-2 text-[13px] text-muted">
          {n}
        </p>
      ))}
    </section>
  );
}
