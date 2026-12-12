import { DataUnavailable } from "@/components/DataUnavailable";
import { OpportunityGrid } from "@/components/OpportunityGrid";
import { QuestionFindings } from "@/components/QuestionFindings";
import { ThemeExplorer } from "@/components/ThemeExplorer";
import { loadOpportunities, loadQuestions, loadThemes } from "@/lib/data";
import { formatNumber } from "@/lib/format";

export default async function ThemesPage() {
  const [themes, opportunities, questions] = await Promise.all([
    loadThemes(),
    loadOpportunities(),
    loadQuestions(),
  ]);

  if (!themes) {
    return <DataUnavailable file="public/data/themes.json" />;
  }

  return (
    <div className="stack">
      <section className="hero">
        <div>
          <p className="eyebrow">Findings and opportunities</p>
          <h1>What public conversations reveal about repeat booking</h1>
          <p className="lead">
            {formatNumber(themes.total)} reviewed themes across demand triggers,
            unmet needs, rebooking reasons and post-service expectations. Every
            theme links back to its own evidence file and public quotes.
          </p>
        </div>
        <aside className="hero-aside">
          <p className="section-kicker">Read this as</p>
          <strong>Patterns, not rates</strong>
          <p className="muted">
            Themes show what people chose to write publicly. They do not tell us
            what all customers do or why quiet churners leave.
          </p>
          <p className="tiny-note">{themes.limitation}</p>
        </aside>
      </section>

      <section id="opportunities" aria-labelledby="opportunities-heading">
        <div className="section-heading">
          <div>
            <p className="section-kicker">Where to act next</p>
            <h2 id="opportunities-heading">Opportunities grounded in reviewed themes</h2>
          </div>
          <p>
            Each opportunity points to a theme with public evidence. Treat the
            action as a hypothesis to test, not a proven intervention.
          </p>
        </div>
        {opportunities ? (
          <OpportunityGrid opportunities={opportunities.opportunities} />
        ) : (
          <DataUnavailable file="public/data/opportunities.json" />
        )}
      </section>

      <section id="questions" aria-labelledby="questions-heading">
        <div className="section-heading">
          <div>
            <p className="section-kicker">Question by question</p>
            <h2 id="questions-heading">Answers with evidence strength attached</h2>
          </div>
          <p>
            Open a question to see the top themes or values, segment splits and
            an example public quote.
          </p>
        </div>
        {questions ? (
          <QuestionFindings questions={questions.questions} />
        ) : (
          <DataUnavailable file="public/data/questions.json" />
        )}
      </section>

      <section id="themes" aria-labelledby="themes-heading">
        <div className="section-heading">
          <div>
            <p className="section-kicker">Theme explorer</p>
            <h2 id="themes-heading">Browse every reviewed theme</h2>
          </div>
          <p>
            Filter by extraction field or search the theme names and definitions.
            Small themes are labelled thin rather than promoted as conclusions.
          </p>
        </div>
        <ThemeExplorer fields={themes.fields} themes={themes.themes} />
      </section>

      <section className="callout" aria-labelledby="cannot-answer">
        <h2 id="cannot-answer">What public data cannot answer</h2>
        <p>
          This analysis cannot measure the size of the silent-churner segment,
          compare it with customers who never post, or attribute causality to any
          single service failure. It also cannot estimate 90-day repeat-booking
          rates from public text.
        </p>
        <p className="muted">
          Use these findings to form hypotheses and design research with booking
          and account data. Do not use them as a replacement for retention
          analytics.
        </p>
      </section>
    </div>
  );
}
