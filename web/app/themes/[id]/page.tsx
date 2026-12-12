import type { Metadata } from "next";
import Link from "next/link";
import { DataUnavailable } from "@/components/DataUnavailable";
import { EvidenceBadge } from "@/components/EvidenceBadge";
import { QuoteCard } from "@/components/QuoteCard";
import { SplitBars } from "@/components/SplitBars";
import { loadThemeEvidence, loadThemeIds, loadThemes } from "@/lib/data";
import { formatNumber, titleCase } from "@/lib/format";

export const dynamicParams = false;

export async function generateStaticParams() {
  const ids = await loadThemeIds();
  return ids.map((id) => ({ id }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ id: string }>;
}): Promise<Metadata> {
  const { id } = await params;
  const theme = await loadThemeEvidence(id);
  return {
    title: theme ? `${theme.name} · Repeat-booking discovery engine` : "Theme evidence",
  };
}

const splitTitles: Record<string, string> = {
  source_type: "Source",
  star_band: "Star rating",
  category: "Service category",
  rebooked: "Rebooked",
  rebook_evidence: "Rebook evidence",
};

export default async function ThemeEvidencePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const [theme, themes] = await Promise.all([loadThemeEvidence(id), loadThemes()]);

  if (!theme) {
    return <DataUnavailable file={`public/data/evidence/${id}.json`} />;
  }

  const related =
    themes?.themes
      .filter((item) => item.field === theme.field && item.id !== theme.id)
      .sort((a, b) => b.size - a.size)
      .slice(0, 3) ?? [];

  return (
    <div className="stack">
      <div>
        <p className="breadcrumbs">
          <Link href="/themes#themes">Themes</Link> / {theme.fieldLabel}
        </p>
        <section className="detail-hero">
          <div>
            <div className="detail-header">
              <span className="field-pill">{theme.fieldLabel}</span>
              <EvidenceBadge strength={theme.evidenceStrength} />
            </div>
            <h1>{theme.name}</h1>
            <p className="definition">{theme.definition}</p>
          </div>
          <div className="detail-facts" aria-label="Theme facts">
            <div className="detail-fact">
              <p className="label">Responses</p>
              <p className="value">{formatNumber(theme.size)}</p>
            </div>
            <div className="detail-fact">
              <p className="label">Share of field</p>
              <p className="value">{theme.sharePct.toFixed(1)}%</p>
            </div>
            <div className="detail-fact">
              <p className="label">Cluster</p>
              <p className="value">{theme.cluster}</p>
            </div>
            <div className="detail-fact">
              <p className="label">Confidence</p>
              <p className="value">{titleCase(theme.confidence)}</p>
            </div>
          </div>
        </section>
      </div>

      <section className="panel" aria-labelledby="review-note">
        <h2 id="review-note">Review note</h2>
        <p>{theme.reviewNote}</p>
        {theme.originalName !== theme.name ? (
          <p className="muted">
            Original AI name: <strong>{theme.originalName}</strong>
          </p>
        ) : null}
        {theme.mergedFrom.length ? (
          <p className="muted">
            Merged from cluster IDs: {theme.mergedFrom.join(", ")}.
          </p>
        ) : null}
        {theme.splitSuggestion ? (
          <p className="muted">AI split suggestion: {theme.splitSuggestion}</p>
        ) : null}
      </section>

      <section aria-labelledby="quotes-heading">
        <div className="section-heading">
          <div>
            <p className="section-kicker">Evidence</p>
            <h2 id="quotes-heading">Public quotes in this theme</h2>
          </div>
          <p>
            Quotes are stripped of handles and other personal identifiers. IDs
            are internal evidence references.
          </p>
        </div>
        <div className="quote-stack">
          {theme.quotes.map((quote) => (
            <QuoteCard key={quote.id} quote={quote} />
          ))}
        </div>
      </section>

      <section aria-labelledby="splits-heading">
        <div className="section-heading">
          <div>
            <p className="section-kicker">Splits</p>
            <h2 id="splits-heading">Who is represented in this theme</h2>
          </div>
          <p>
            Small-n cells are marked so a thin split is not read as a stable
            pattern.
          </p>
        </div>
        <div className="split-grid">
          {Object.entries(theme.allSplits).map(([key, rows]) => (
            <SplitBars key={key} title={splitTitles[key] ?? titleCase(key)} rows={rows} />
          ))}
        </div>
      </section>

      <section className="callout" aria-labelledby="theme-limitation">
        <h2 id="theme-limitation">Interpretation limit</h2>
        <p>{theme.limitation}</p>
      </section>

      {related.length ? (
        <section aria-labelledby="related-heading">
          <div className="section-heading">
            <div>
              <p className="section-kicker">Same field</p>
              <h2 id="related-heading">Related reviewed themes</h2>
            </div>
          </div>
          <div className="theme-grid">
            {related.map((item) => (
              <article className="theme-card" key={item.id}>
                <span className="field-pill">{item.fieldLabel}</span>
                <h3 className="theme-title">
                  <Link href={`/themes/${item.id}`}>{item.name}</Link>
                </h3>
                <p className="theme-definition">{item.definition}</p>
                <div className="theme-footer">
                  <EvidenceBadge strength={item.evidenceStrength} />
                  <span className="muted">{formatNumber(item.size)} responses</span>
                </div>
              </article>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
