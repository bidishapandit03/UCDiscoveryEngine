import type { QuestionResult } from "@/lib/types";
import { formatNumber } from "@/lib/format";
import { EvidenceBadge } from "./EvidenceBadge";
import { QuoteCard } from "./QuoteCard";
import { SegmentTable } from "./SegmentTable";

function ValueRows({
  values,
}: {
  values: { value: string; count: number; share_of_present_pct: number }[];
}) {
  const max = values[0]?.count ?? 1;
  return (
    <ul className="value-list">
      {values.slice(0, 5).map((item) => (
        <li className="value-row" key={item.value}>
          <span className="value-name">{item.value}</span>
          <span className="value-count">
            {formatNumber(item.count)} · {item.share_of_present_pct.toFixed(1)}%
          </span>
          <div className="bar-track" aria-hidden="true">
            <span
              className="bar-fill"
              style={{ width: `${Math.max((item.count / max) * 100, 2)}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}

function QuestionCard({ question }: { question: QuestionResult }) {
  const topThemes = question.topThemes.flatMap((group) =>
    group.themes.slice(0, 5).map((theme) => ({
      value: theme.theme,
      count: theme.count,
      share_of_present_pct: theme.share_of_themed_pct,
      evidence_strength: theme.evidence_strength,
      quotes: theme.quotes,
    })),
  );
  const valueGroups = question.topValues.map((group) => ({
    ...group,
    values: group.values.slice(0, 5),
  }));
  const quote =
    question.topThemes[0]?.themes[0]?.quotes[0] ??
    question.topValues[0]?.values[0]?.quotes[0] ??
    null;

  return (
    <details className="card question-card">
      <summary>
        <span className="question-id">{question.id}</span>
        <h3 className="question-title">{question.title}</h3>
        <span className="question-summary-meta">
          <EvidenceBadge strength={question.evidenceStrength} />{" "}
          {formatNumber(question.nPresent)} of {formatNumber(question.nTotal)} items
        </span>
      </summary>
      <div className="question-body">
        <p className="question-narrative">{question.narrative}</p>

        {topThemes.length ? (
          <div className="question-section">
            <h4>Top themes</h4>
            <ValueRows values={topThemes} />
          </div>
        ) : null}

        {valueGroups.map((group) => (
          <div className="question-section" key={group.field}>
            <h4>{group.fieldLabel} values</h4>
            <ValueRows values={group.values} />
          </div>
        ))}

        {question.comparisonNote ? (
          <div className="callout question-section">
            <p>{question.comparisonNote}</p>
          </div>
        ) : null}

        {question.segmentTables.length ? (
          <div className="question-section">
            <h4>Segment splits</h4>
            {question.segmentTables.map((table) => (
              <SegmentTable key={table.field} table={table} limit={8} />
            ))}
          </div>
        ) : null}

        {quote ? (
          <div className="question-section">
            <h4>Example public quote</h4>
            <QuoteCard quote={quote} />
          </div>
        ) : null}

        <p className="tiny-note">{question.limitation}</p>
      </div>
    </details>
  );
}

export function QuestionFindings({ questions }: { questions: QuestionResult[] }) {
  return (
    <div className="question-grid">
      {questions.map((question) => (
        <QuestionCard key={question.id} question={question} />
      ))}
    </div>
  );
}
