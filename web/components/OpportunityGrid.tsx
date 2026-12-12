import Link from "next/link";
import type { Opportunity } from "@/lib/types";
import { formatNumber } from "@/lib/format";
import { EvidenceBadge } from "./EvidenceBadge";

export function OpportunityGrid({ opportunities }: { opportunities: Opportunity[] }) {
  return (
    <div className="opportunity-grid">
      {opportunities.map((opportunity) => (
        <article className="opportunity-card" key={opportunity.id}>
          <span className="field-pill">{opportunity.fieldLabel}</span>
          <h3>{opportunity.title}</h3>
          <p className="opportunity-theme">
            Linked theme: {opportunity.themeName}
          </p>
          <p className="opportunity-action">{opportunity.action}</p>
          <p className="tiny-note">
            {opportunity.why} {formatNumber(opportunity.size)} responses ·{" "}
            {opportunity.sharePct.toFixed(1)}% of field.
          </p>
          <div className="opportunity-footer">
            <EvidenceBadge strength={opportunity.evidenceStrength} />
            <Link className="text-link" href={`/themes/${opportunity.themeId}`}>
              See supporting evidence
            </Link>
          </div>
        </article>
      ))}
    </div>
  );
}
