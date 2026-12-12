import { DataUnavailable } from "@/components/DataUnavailable";
import { loadPipeline, loadSummary } from "@/lib/data";
import { formatNumber } from "@/lib/format";
import type { SourceRow } from "@/lib/types";

function SourceTable({
  title,
  rows,
  note,
}: {
  title: string;
  rows: SourceRow[];
  note?: string;
}) {
  return (
    <section>
      <div className="section-heading">
        <div>
          <p className="section-kicker">Provenance</p>
          <h2>{title}</h2>
        </div>
        <p>{note}</p>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Source</th>
              <th scope="col" className="numeric">
                Raw
              </th>
              <th scope="col" className="numeric">
                Clean
              </th>
              <th scope="col" className="numeric">
                Booking-relevant
              </th>
              <th scope="col">Clean kept</th>
              <th scope="col">Booking share</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.source}>
                <th scope="row">{row.label}</th>
                <td className="numeric">{row.raw ? formatNumber(row.raw) : "n/a"}</td>
                <td className="numeric">{formatNumber(row.clean)}</td>
                <td className="numeric">{formatNumber(row.booking)}</td>
                <td>{row.cleanPct}</td>
                <td>{row.bookingPct}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default async function PipelinePage() {
  const [pipeline, summary] = await Promise.all([loadPipeline(), loadSummary()]);

  if (!pipeline) {
    return <DataUnavailable file="public/data/pipeline.json" />;
  }

  const maxFunnel = Math.max(...pipeline.funnel.map((row) => row.value), 1);
  const booking = pipeline.funnel.find((row) =>
    row.label.toLowerCase().includes("booking"),
  );

  return (
    <div className="stack">
      <section className="hero">
        <div>
          <p className="eyebrow">Method and data snapshot</p>
          <h1>{pipeline.title}</h1>
          <p className="lead">{pipeline.intro}</p>
        </div>
        <aside className="hero-aside">
          <p className="section-kicker">Working dataset</p>
          <strong>{booking ? formatNumber(booking.value) : "—"}</strong>
          <p className="muted">
            booking-relevant conversations after cleaning, extraction and
            reliability filters.
          </p>
          <p className="tiny-note">{pipeline.limitation}</p>
        </aside>
      </section>

      {summary ? (
        <section aria-labelledby="headline-findings">
          <div className="section-heading">
            <div>
              <p className="section-kicker">Headline signals</p>
              <h2 id="headline-findings">What stands out first</h2>
            </div>
            <p>
              These are descriptive patterns in public text, not retention
              estimates.
            </p>
          </div>
          <div className="insight-grid">
            {summary.insights.map((insight) => (
              <article className="card insight-card" key={insight.label}>
                <p className="insight-label">{insight.label}</p>
                <p className="insight-value">{insight.value}</p>
                <p className="insight-detail">{insight.detail}</p>
              </article>
            ))}
          </div>
        </section>
      ) : null}

      <section className="panel" aria-labelledby="funnel-heading">
        <div className="section-heading">
          <div>
            <p className="section-kicker">Volume</p>
            <h2 id="funnel-heading">From raw public rows to relevant conversations</h2>
          </div>
          <p>
            Cleaning removes duplicates and irrelevant text. The booking filter
            isolates conversations that can speak to repeat behaviour.
          </p>
        </div>
        <div className="funnel">
          {pipeline.funnel.map((row) => (
            <div className="funnel-row" key={row.label}>
              <span className="funnel-label">{row.label}</span>
              <span className="funnel-track" aria-hidden="true">
                <span
                  className="funnel-fill"
                  style={{ width: `${(row.value / maxFunnel) * 100}%` }}
                />
              </span>
              <span className="funnel-value">{formatNumber(row.value)}</span>
            </div>
          ))}
        </div>
        <p className="table-note">
          The cleaned total includes investor-document passages that do not have a
          current raw-file snapshot. Structured extraction covers the four public
          customer sources.
        </p>
      </section>

      <section aria-labelledby="workflow-heading">
        <div className="section-heading">
          <div>
            <p className="section-kicker">Workflow</p>
            <h2 id="workflow-heading">Five stages, with the seams visible</h2>
          </div>
          <p>
            Manual review sits between clustering and reporting so unstable AI
            themes do not become product conclusions by default.
          </p>
        </div>
        <div className="stage-list">
          {pipeline.stages.map((stage) => (
            <article className="stage-card" key={stage.id}>
              <span className="stage-number" aria-hidden="true">
                {stage.number}
              </span>
              <div>
                <h3>{stage.title}</h3>
                <p className="stage-summary">{stage.summary}</p>
                <div className="metric-row">
                  {stage.metrics.map((metric) => (
                    <span className="metric-pill" key={metric.label}>
                      {metric.label}
                      <strong>
                        {typeof metric.value === "number"
                          ? formatNumber(metric.value)
                          : metric.value}
                      </strong>
                    </span>
                  ))}
                </div>
                <ul className="detail-list">
                  {stage.details.map((detail) => (
                    <li key={detail}>{detail}</li>
                  ))}
                </ul>
              </div>
            </article>
          ))}
        </div>
      </section>

      <SourceTable
        title="Customer sources"
        rows={pipeline.customerSources}
        note="Star ratings are present for app-store sources; Reddit and YouTube are analysed in the not-rated bucket."
      />

      <SourceTable
        title="Document context, kept separate"
        rows={pipeline.documentSources}
        note={pipeline.sourceNote}
      />

      <section className="callout" aria-labelledby="pipeline-limitation">
        <h2 id="pipeline-limitation">What this pipeline cannot see</h2>
        <p>{pipeline.limitation}</p>
        <p className="muted">
          Public posts over-represent strong opinions. A customer who simply
          stops booking is usually absent from this dataset, so churn counts are
          not population churn rates.
        </p>
      </section>
    </div>
  );
}
