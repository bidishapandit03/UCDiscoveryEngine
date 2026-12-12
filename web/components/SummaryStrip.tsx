import { loadSummary } from "@/lib/data";
import { DataUnavailable } from "./DataUnavailable";

export async function SummaryStrip() {
  const summary = await loadSummary();

  if (!summary) {
    return (
      <div className="container summary-shell">
        <DataUnavailable file="public/data/summary.json" />
      </div>
    );
  }

  return (
    <section className="summary-shell" aria-labelledby="summary-heading">
      <div className="container">
        <h2 className="visually-hidden" id="summary-heading">
          Analysis at a glance
        </h2>
        <div className="summary-strip">
          {summary.stats.map((stat) => (
            <div className="summary-stat" key={stat.label}>
              <p className="summary-label">{stat.label}</p>
              <p className="summary-value">{stat.value}</p>
              <p className="summary-detail">{stat.detail}</p>
            </div>
          ))}
        </div>
        <p className="summary-note">
          {summary.sourceNote} <span aria-hidden="true">·</span> {summary.limitation}
        </p>
      </div>
    </section>
  );
}
