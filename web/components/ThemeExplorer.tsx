"use client";

import Link from "next/link";
import { useId, useMemo, useState } from "react";
import type { FieldMeta, ThemeSummary } from "@/lib/types";
import { EvidenceBadge } from "./EvidenceBadge";
import { formatNumber, sourceLabel } from "@/lib/format";

interface ThemeExplorerProps {
  fields: FieldMeta[];
  themes: ThemeSummary[];
}

export function ThemeExplorer({ fields, themes }: ThemeExplorerProps) {
  const searchId = useId();
  const [activeField, setActiveField] = useState("all");
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return themes.filter((theme) => {
      const fieldMatch = activeField === "all" || theme.field === activeField;
      const textMatch =
        !needle ||
        theme.name.toLowerCase().includes(needle) ||
        theme.definition.toLowerCase().includes(needle) ||
        theme.fieldLabel.toLowerCase().includes(needle);
      return fieldMatch && textMatch;
    });
  }, [activeField, query, themes]);

  return (
    <div>
      <div className="filter-bar">
        <label className="search-label" htmlFor={searchId}>
          Search themes
          <input
            id={searchId}
            className="search-input"
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Try support, pricing, cleaning, warranty…"
          />
        </label>
        <div className="filter-buttons" aria-label="Filter by extraction field">
          <button
            type="button"
            className="filter-button"
            aria-pressed={activeField === "all"}
            onClick={() => setActiveField("all")}
          >
            All themes ({themes.length})
          </button>
          {fields.map((field) => (
            <button
              key={field.field}
              type="button"
              className="filter-button"
              aria-pressed={activeField === field.field}
              onClick={() => setActiveField(field.field)}
            >
              {field.label} ({field.count})
            </button>
          ))}
        </div>
      </div>

      <p className="results-line" role="status" aria-live="polite">
        Showing {filtered.length} of {themes.length} reviewed themes
        {query ? ` for “${query}”` : ""}.
      </p>

      {filtered.length ? (
        <div className="theme-grid">
          {filtered.map((theme) => (
            <article className="theme-card" key={theme.id}>
              <span className="field-pill">{theme.fieldLabel}</span>
              <h3 className="theme-title">
                <Link href={`/themes/${theme.id}`}>{theme.name}</Link>
              </h3>
              <p className="theme-definition">{theme.definition}</p>
              <div className="theme-meta">
                <span>{formatNumber(theme.size)} responses</span>
                <span>{theme.sharePct.toFixed(1)}% of field</span>
                {theme.topSource ? (
                  <span>Top source: {sourceLabel(theme.topSource.label)}</span>
                ) : null}
              </div>
              <div className="theme-footer">
                <EvidenceBadge strength={theme.evidenceStrength} />
                <Link className="text-link" href={`/themes/${theme.id}`}>
                  View evidence
                </Link>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="empty-state">
          <p>No themes match this search and filter.</p>
          <p>Try a broader term or reset to all themes.</p>
        </div>
      )}
    </div>
  );
}
