import { titleCase } from "@/lib/format";
import type { SplitRow } from "@/lib/types";

export function SplitBars({
  title,
  rows,
  limit = 6,
}: {
  title: string;
  rows: SplitRow[];
  limit?: number;
}) {
  if (!rows.length) {
    return null;
  }

  return (
    <section className="split-block" aria-label={title}>
      <h4>{title}</h4>
      <ul className="split-list">
        {rows.slice(0, limit).map((row) => (
          <li key={row.label}>
            <div className="split-label">
              <span>{titleCase(row.label)}</span>
              <span className="tabular">
                {row.count} · {row.percent.toFixed(1)}%
              </span>
            </div>
            <div className="bar-track" aria-hidden="true">
              <span className="bar-fill" style={{ width: `${Math.max(row.percent, 1)}%` }} />
            </div>
            {row.smallN ? <p className="tiny-note">Small n</p> : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
