import type { EvidenceStrength } from "@/lib/types";

const labels: Record<EvidenceStrength, string> = {
  strong: "Strong",
  moderate: "Moderate",
  thin: "Thin",
};

const descriptions: Record<EvidenceStrength, string> = {
  strong: "Enough public data to treat as a pattern.",
  moderate: "Some public evidence, but not enough for a firm claim.",
  thin: "Sparse public evidence. Treat as a lead, not a conclusion.",
};

export function EvidenceBadge({ strength }: { strength: EvidenceStrength }) {
  return (
    <span
      className={`badge badge-${strength}`}
      title={descriptions[strength]}
    >
      <span className="badge-mark" aria-hidden="true" />
      {labels[strength]}
    </span>
  );
}
