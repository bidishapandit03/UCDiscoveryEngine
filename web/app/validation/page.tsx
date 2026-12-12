import { DataUnavailable } from "@/components/DataUnavailable";
import { loadValidation } from "@/lib/data";
import { formatNumber, formatPercent } from "@/lib/format";

export default async function ValidationPage() {
  const validation = await loadValidation();

  if (!validation) {
    return <DataUnavailable file="public/data/validation.json" />;
  }

  const lowest = [...validation.agreementMetrics].sort(
    (a, b) => a.agreementPct - b.agreementPct,
  )[0];
  const evidenceLogUrl = process.env.NEXT_PUBLIC_EVIDENCE_LOG_URL?.trim();

  return (
    <div className="stack">
      <section className="hero">
        <div>
          <p className="eyebrow">Validation and limits</p>
          <h1>{validation.title}</h1>
          <p className="lead">{validation.intro}</p>
        </div>
        <aside className="hero-aside">
          <p className="section-kicker">Weakest field</p>
          <strong>{lowest.label}</strong>
          <p className="muted">
            {formatPercent(lowest.agreementPct)} exact-match agreement on{" "}
            {lowest.n} golden rows. This is why the field is shown with a caveat,
            not quietly removed.
          </p>
        </aside>
      </section>

      <section className="stat-row" aria-label="Validation summary">
        <article className="stat-card">
          <p className="label">Golden rows</p>
          <p className="value">{validation.golden.joinedRows}</p>
          <p className="detail">
            {validation.golden.goldRows} hand-labelled ·{" "}
            {validation.golden.predictionRows} predictions
          </p>
        </article>
        <article className="stat-card">
          <p className="label">Quote verbatim</p>
          <p className="value">{formatPercent(validation.quoteCheck.verbatimPct, 0)}</p>
          <p className="detail">
            {validation.quoteCheck.verbatim}/{validation.quoteCheck.checked} checked
            quotes matched source text
          </p>
        </article>
        <article className="stat-card">
          <p className="label">Rated items that are 1–2 star</p>
          <p className="value">{formatPercent(validation.bias.oneTwoStarPct, 0)}</p>
          <p className="detail">
            Public text skews negative; source and star splits are always shown
          </p>
        </article>
      </section>

      <section aria-labelledby="agreement-heading">
        <div className="section-heading">
          <div>
            <p className="section-kicker">Golden set</p>
            <h2 id="agreement-heading">Exact-match agreement by field</h2>
          </div>
          <p>
            Prompt version {validation.golden.promptVersion}. Agreement measures
            labelling consistency on this small hand-labelled set, not accuracy
            on the population.
          </p>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Field</th>
                <th scope="col" className="numeric">
                  N
                </th>
                <th scope="col" className="numeric">
                  Matches
                </th>
                <th scope="col" className="numeric">
                  Agreement
                </th>
                <th scope="col" className="numeric">
                  False positives
                </th>
                <th scope="col" className="numeric">
                  False negatives
                </th>
              </tr>
            </thead>
            <tbody>
              {validation.agreementMetrics.map((metric) => (
                <tr key={metric.field}>
                  <th scope="row">{metric.label}</th>
                  <td className="numeric">{metric.n}</td>
                  <td className="numeric">{metric.matches}</td>
                  <td className="numeric">{formatPercent(metric.agreementPct)}</td>
                  <td className="numeric">{metric.falsePositives}</td>
                  <td className="numeric">{metric.falseNegatives}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel" aria-labelledby="quotes-heading">
        <div className="section-heading">
          <div>
            <p className="section-kicker">Quote integrity</p>
            <h2 id="quotes-heading">Verbatim evidence check</h2>
          </div>
          <p>
            Quotes shown in the report are checked against the original stripped
            public text.
          </p>
        </div>
        <div className="stat-row">
          <article className="stat-card">
            <p className="label">Checked</p>
            <p className="value">{validation.quoteCheck.checked}</p>
            <p className="detail">Golden-set prediction quotes</p>
          </article>
          <article className="stat-card">
            <p className="label">Verbatim</p>
            <p className="value">{validation.quoteCheck.verbatim}</p>
            <p className="detail">Matched the source text exactly</p>
          </article>
          <article className="stat-card">
            <p className="label">Not verbatim</p>
            <p className="value">{validation.quoteCheck.notVerbatim}</p>
            <p className="detail">
              Example ID <code>{validation.quoteCheck.exampleId}</code>
            </p>
          </article>
        </div>
        <p className="table-note">
          Non-verbatim example: “{validation.quoteCheck.exampleQuote}”
        </p>
      </section>

      <section aria-labelledby="bias-heading">
        <div className="section-heading">
          <div>
            <p className="section-kicker">Bias check</p>
            <h2 id="bias-heading">Who is over-represented in public text</h2>
          </div>
          <p>
            Star ratings are available only for app-store reviews. Reddit and
            YouTube sit in the not-rated bucket, so source and star splits matter.
          </p>
        </div>
        <div className="callout">
          <p>
            {validation.bias.oneTwoStar} of {validation.bias.rated} rated items are
            1–2 star ({formatPercent(validation.bias.oneTwoStarPct)}).{" "}
            {validation.bias.fourFiveNoSignal} of{" "}
            {validation.bias.fourFiveStar} 4–5 star items have no rebook signal (
            {formatPercent(validation.bias.fourFiveNoSignalPct)}).
          </p>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Source</th>
                <th scope="col" className="numeric">
                  N
                </th>
                <th scope="col" className="numeric">
                  1–2 star
                </th>
                <th scope="col" className="numeric">
                  1–2 star share
                </th>
                <th scope="col" className="numeric">
                  4–5 star, no signal
                </th>
                <th scope="col" className="numeric">
                  Not rated
                </th>
              </tr>
            </thead>
            <tbody>
              {validation.bias.sourceRows.map((row) => (
                <tr key={row.source}>
                  <th scope="row">{row.label}</th>
                  <td className="numeric">{formatNumber(row.n)}</td>
                  <td className="numeric">{row.oneTwoStar}</td>
                  <td className="numeric">{row.oneTwoStarPct}</td>
                  <td className="numeric">{row.fourFiveNoSignal}</td>
                  <td className="numeric">{row.notRatedPct}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="split-grid" aria-label="Failures and corrections">
        <article className="card">
          <p className="section-kicker">Known failures</p>
          <h2>Where the extractor disagrees</h2>
          <ul className="clean-list">
            {validation.knownFailures.map((failure) => (
              <li key={failure}>{failure}</li>
            ))}
          </ul>
        </article>
        <article className="card">
          <p className="section-kicker">Corrections</p>
          <h2>What was changed after review</h2>
          <ul className="clean-list">
            {validation.corrections.map((correction) => (
              <li key={correction}>{correction}</li>
            ))}
          </ul>
        </article>
      </section>

      <section className="callout" aria-labelledby="limitations-heading">
        <h2 id="limitations-heading">Limitations to carry into every decision</h2>
        <ul className="clean-list">
          {validation.limitations.map((limitation) => (
            <li key={limitation}>{limitation}</li>
          ))}
        </ul>
      </section>

      {evidenceLogUrl ? (
        <section aria-labelledby="evidence-log-heading">
          <div className="section-heading">
            <div>
              <p className="section-kicker">Audit trail</p>
              <h2 id="evidence-log-heading">Full evidence log</h2>
            </div>
          </div>
          <p>
            <a
              className="text-link"
              href={evidenceLogUrl}
              target="_blank"
              rel="noreferrer"
            >
              Open the evidence log
            </a>
          </p>
        </section>
      ) : null}
    </div>
  );
}
