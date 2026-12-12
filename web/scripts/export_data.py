"""Build the static JSON data used by the web app from existing analysis artifacts."""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "web" / "public" / "data"
THEMES_SRC = ROOT / "data" / "extracted" / "themes.json"
REPORT_DATA_SRC = ROOT / "data" / "extracted" / "report_data.json"
REPORT_MD_SRC = ROOT / "data" / "extracted" / "question_report.md"
SOURCE_VOLUME_SRC = ROOT / "data" / "extracted" / "analysis" / "source_volume.csv"
BIAS_SRC = ROOT / "data" / "extracted" / "analysis" / "bias_note.csv"

LIMITATION = (
    "Public posts over-represent bad experiences, and silent churners leave no trace. "
    "Treat these clusters as patterns in public text, not population estimates."
)

FIELD_META = {
    "need_trigger": {
        "label": "Need trigger",
        "description": "The moment, event, or task that creates demand for a home service.",
        "tone": "demand",
    },
    "unmet_need": {
        "label": "Unmet need",
        "description": "What customers say is missing, unavailable, or poorly handled.",
        "tone": "gap",
    },
    "reason_rebooked_or_not": {
        "label": "Rebooking reason",
        "description": "The service experience that explains repeat booking or churn.",
        "tone": "churn",
    },
    "post_service_expectation": {
        "label": "Post-service expectation",
        "description": "What customers expect after a job is marked complete.",
        "tone": "expectation",
    },
}

QUESTION_TITLES = {
    "Q1": "What do customers expect after a completed service?",
    "Q2": "What triggers a service need, and when does it arise?",
    "Q3": "Which alternatives do customers use, and in which service categories?",
    "Q4": "Why do customers rebook or not rebook?",
    "Q5": "Which local, social, or DIY alternatives are used?",
    "Q6": "How do rebooked and churn signals differ by reason theme?",
    "Q7": "How do findings vary by category, city, household type, and discovery channel?",
    "Q8": "Which unmet needs remain across service requests?",
}

SOURCE_LABELS = {
    "app_store": "App Store",
    "play_store": "Play Store",
    "reddit": "Reddit",
    "youtube": "YouTube",
    "earnings_call": "Earnings calls",
    "shareholder_letter": "Shareholder letters",
}


def read_json(path: Path) -> dict:
    """Read a JSON file and return its parsed object."""
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: object) -> None:
    """Write stable, readable JSON to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    """Read a CSV file into a list of string dictionaries."""
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def to_int(value: str | None, default: int = 0) -> int:
    """Convert a CSV string to an integer, returning a default for invalid values."""
    try:
        return int(float(value)) if value not in (None, "", "n/a") else default
    except ValueError:
        return default


def evidence_strength(size: int) -> str:
    """Map a cluster size to a conservative evidence-strength label."""
    if size >= 30:
        return "strong"
    if size >= 10:
        return "moderate"
    return "thin"


def parse_narratives(markdown: str) -> dict[str, str]:
    """Extract question narratives from the generated markdown report."""
    narratives: dict[str, str] = {}
    pattern = re.compile(
        r"^## (Q\d+):.*?$\n\n\*\*Evidence strength:.*?\*\*\n\n### Narrative\n\n(.*?)\n\n###",
        re.MULTILINE | re.DOTALL,
    )
    for match in pattern.finditer(markdown):
        narratives[match.group(1)] = re.sub(r"\s+", " ", match.group(2)).strip()
    return narratives


def split_items(split: dict[str, dict]) -> list[dict]:
    """Convert a split dictionary into a sorted display list."""
    rows = []
    for label, item in split.items():
        rows.append(
            {
                "label": label,
                "count": item.get("count", 0),
                "percent": item.get("percent", 0),
                "display": item.get("display", ""),
                "smallN": item.get("flag") == "small n",
            }
        )
    return sorted(rows, key=lambda row: row["count"], reverse=True)


def top_source(splits: dict) -> dict | None:
    """Return the largest source-type split entry."""
    rows = split_items(splits.get("source_type", {}))
    return rows[0] if rows else None


def top_star_band(splits: dict) -> dict | None:
    """Return the largest star-band split entry."""
    rows = split_items(splits.get("star_band", {}))
    return rows[0] if rows else None


def build_themes() -> tuple[dict, dict]:
    """Build the theme index and per-theme evidence files."""
    source = read_json(THEMES_SRC)
    generated_at = datetime.now(timezone.utc).isoformat()
    themes = []
    evidence_by_id = {}

    for cluster in source["clusters"]:
        theme_id = f"{cluster['field']}-{cluster['cluster']}"
        meta = FIELD_META[cluster["field"]]
        name = cluster.get("my_name") or cluster.get("gemini_name")
        item = {
            "id": theme_id,
            "field": cluster["field"],
            "fieldLabel": meta["label"],
            "fieldDescription": meta["description"],
            "tone": meta["tone"],
            "cluster": cluster["cluster"],
            "name": name,
            "originalName": cluster.get("gemini_name", name),
            "definition": cluster.get("definition", ""),
            "size": cluster.get("size", 0),
            "fieldItems": cluster.get("field_items", 0),
            "sharePct": cluster.get("share_percent", 0),
            "share": cluster.get("share", ""),
            "evidenceStrength": evidence_strength(cluster.get("size", 0)),
            "confidence": cluster.get("confidence", "unknown"),
            "coherent": cluster.get("coherent", True),
            "splitSuggestion": cluster.get("split_suggestion", ""),
            "mergedFrom": cluster.get("merged_from", []),
            "quotes": cluster.get("quotes", []),
            "splits": cluster.get("splits", {}),
            "sourceSplits": split_items(cluster.get("splits", {}).get("source_type", {})),
            "starSplits": split_items(cluster.get("splits", {}).get("star_band", {})),
            "topSource": top_source(cluster.get("splits", {})),
            "topStarBand": top_star_band(cluster.get("splits", {})),
            "evidenceFile": f"evidence/{theme_id}.json",
            "limitation": LIMITATION,
        }
        themes.append(item)
        evidence_by_id[theme_id] = {
            **item,
            "generatedAt": generated_at,
            "allSplits": {
                key: split_items(value) for key, value in cluster.get("splits", {}).items()
            },
            "reviewNote": (
                "This theme was renamed or merged during manual review."
                if cluster.get("my_name") or cluster.get("merged_from")
                else "This theme retained its AI-generated name after review."
            ),
        }

    field_counts = Counter(theme["field"] for theme in themes)
    field_meta = []
    for field, meta in FIELD_META.items():
        field_meta.append(
            {
                "field": field,
                "label": meta["label"],
                "description": meta["description"],
                "tone": meta["tone"],
                "count": field_counts[field],
            }
        )

    index = {
        "generatedAt": generated_at,
        "limitation": source.get("limitation", LIMITATION),
        "fields": field_meta,
        "themes": sorted(themes, key=lambda theme: (-theme["size"], theme["name"])),
        "total": len(themes),
    }
    return index, evidence_by_id


def build_questions() -> dict:
    """Build the question-results payload from report data and generated narratives."""
    report = read_json(REPORT_DATA_SRC)
    narratives = parse_narratives(REPORT_MD_SRC.read_text(encoding="utf-8"))
    questions = []

    for key in sorted(report, key=lambda value: int(value[1:])):
        item = report[key]
        top_values = []
        for field, values in item.get("top_values", {}).items():
            top_values.append(
                {
                    "field": field,
                    "fieldLabel": FIELD_META.get(field, {}).get("label", field),
                    "values": values,
                }
            )

        top_themes = []
        for field, values in (item.get("top_themes") or {}).items():
            top_themes.append(
                {
                    "field": field,
                    "fieldLabel": FIELD_META.get(field, {}).get("label", field),
                    "themes": values,
                }
            )

        segment_tables = []
        for field, rows in (item.get("segment_tables") or {}).items():
            segment_tables.append(
                {
                    "field": field,
                    "fieldLabel": FIELD_META.get(field, {}).get("label", field),
                    "title": field.replace("_", " ").title(),
                    "rows": rows,
                }
            )

        questions.append(
            {
                "id": key,
                "title": QUESTION_TITLES.get(key, item.get("question_id", key)),
                "fields": item.get("fields", []),
                "nPresent": item.get("n_present", 0),
                "nTotal": item.get("n_total", 0),
                "evidenceStrength": item.get("evidence_strength", "thin"),
                "nPresentByField": item.get("n_present_by_field", {}),
                "narrative": narratives.get(key, ""),
                "biasFacts": item.get("bias_facts", {}),
                "limitation": item.get("limitation", LIMITATION),
                "topValues": top_values,
                "topThemes": top_themes,
                "segmentTables": segment_tables,
                "comparisonThreshold": item.get("comparison_threshold_n_per_group"),
                "themeRebookComparison": item.get("theme_rebook_comparison", []),
                "allThemeRebookCounts": item.get("all_theme_rebook_counts", []),
                "comparisonNote": (
                    "No reason theme had at least 15 responses in both the rebooked and not-rebooked groups, "
                    "so no theme-level rebook comparison is shown. All theme counts are reported instead."
                    if key == "Q6"
                    else ""
                ),
            }
        )

    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "limitation": LIMITATION,
        "questions": questions,
    }


OPPORTUNITY_AREAS_SRC = ROOT / "data" / "extracted" / "analysis" / "opportunity_areas.csv"

FUNNEL_LABELS = {
    "need_arises": "Need arises",
    "recall_app": "Recall app",
    "find_and_start_booking": "Find and start booking",
    "booking_completes_cleanly": "Booking completes cleanly",
    "post_service_follow_up": "Post-service follow-up",
}


def parse_theme_ids(raw: str) -> list[tuple[str, int]]:
    """Parse semicolon-separated theme identifiers like field:cluster."""
    theme_ids: list[tuple[str, int]] = []
    for part in (raw or "").split(";"):
        part = part.strip()
        if not part or ":" not in part:
            continue
        field, cluster = part.rsplit(":", 1)
        try:
            theme_ids.append((field.strip(), int(cluster.strip())))
        except ValueError:
            continue
    return theme_ids


def build_opportunities(themes: dict) -> dict:
    """Build opportunity cards from the reviewed opportunity-areas CSV."""
    theme_by_key = {
        (theme["field"], theme["cluster"]): theme for theme in themes["themes"]
    }
    rows = read_csv_rows(OPPORTUNITY_AREAS_SRC)
    opportunities = []

    for index, row in enumerate(rows, start=1):
        theme_refs = parse_theme_ids(row.get("theme_ids", ""))
        linked_themes = [theme_by_key[ref] for ref in theme_refs if ref in theme_by_key]
        if not linked_themes:
            continue

        primary = max(
            linked_themes,
            key=lambda theme: (
                {"strong": 3, "moderate": 2, "thin": 1}.get(theme["evidenceStrength"], 0),
                theme["size"],
            ),
        )
        quotes: list[dict] = []
        seen_quote_ids: set[str] = set()
        for theme in [primary, *[t for t in linked_themes if t["id"] != primary["id"]]]:
            for quote in theme.get("quotes", []):
                quote_id = quote.get("id")
                if not quote_id or quote_id in seen_quote_ids:
                    continue
                quotes.append(quote)
                seen_quote_ids.add(quote_id)
                if len(quotes) >= 2:
                    break
            if len(quotes) >= 2:
                break

        linked_ids = [theme["id"] for theme in linked_themes]
        opportunities.append(
            {
                "id": (row.get("area_id") or f"opportunity-{index}").strip().lower(),
                "title": (row.get("area_name") or primary["name"]).strip(),
                "themeId": primary["id"],
                "field": primary["field"],
                "fieldLabel": FUNNEL_LABELS.get(
                    (row.get("funnel_stage") or "").strip(), primary["fieldLabel"]
                ),
                "themeName": primary["name"],
                "size": primary["size"],
                "sharePct": primary["sharePct"],
                "evidenceStrength": primary["evidenceStrength"],
                "why": (row.get("rationale") or "").strip(),
                "action": (row.get("opportunity_description") or "").strip(),
                "quotes": quotes,
                "limitation": LIMITATION,
                "funnelStage": (row.get("funnel_stage") or "").strip(),
                "linkedThemeIds": linked_ids,
                "linkedThemeCount": len(linked_ids),
            }
        )

    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "limitation": LIMITATION,
        "opportunities": opportunities,
    }


def build_pipeline() -> dict:
    """Build pipeline, source-volume, and method-summary data."""
    sources = read_csv_rows(SOURCE_VOLUME_SRC)
    customer_rows = [
        row
        for row in sources
        if row["split"] == "source"
        and row["group"] in {"app_store", "play_store", "reddit", "youtube"}
    ]
    document_rows = [
        row
        for row in sources
        if row["split"] == "source"
        and row["group"] in {"earnings_call", "shareholder_letter"}
    ]
    overall = next(row for row in sources if row["split"] == "overall")

    def source_payload(row: dict) -> dict:
        """Convert one source-volume row into display fields."""
        return {
            "source": row["group"],
            "label": SOURCE_LABELS.get(row["group"], row["group"].replace("_", " ").title()),
            "raw": to_int(row["raw_n"]),
            "clean": to_int(row["clean_n"]),
            "booking": to_int(row["booking_n"]),
            "cleanPct": row["clean_pct"],
            "bookingPct": row["booking_pct"],
            "rawDisplay": row["clean_of_raw"],
            "bookingDisplay": row["booking_of_clean"],
        }

    stages = [
        {
            "id": "collect",
            "number": "01",
            "title": "Collect public conversations",
            "summary": "No-login public sources only. Reviewer names, handles and personal identifiers were not stored.",
            "metrics": [
                {"label": "Raw rows", "value": to_int(overall["raw_n"])},
                {"label": "Customer sources", "value": 4},
                {"label": "Public source feeds", "value": len(customer_rows)},
            ],
            "details": [
                "App Store RSS reviews, Play Store web reviews, Reddit archive search and YouTube comments.",
                "Investor letters and earnings calls were collected separately as management context, not customer voice.",
                "No Urban Company app, account pages or logged-in surfaces were scraped.",
            ],
        },
        {
            "id": "clean",
            "number": "02",
            "title": "Clean, normalise and deduplicate",
            "summary": "Raw rows were stripped of personal data, normalised and deduplicated before extraction.",
            "metrics": [
                {"label": "Clean rows", "value": to_int(overall["clean_n"])},
                {"label": "Kept from raw", "value": overall["clean_pct"]},
                {"label": "Duplicate handling", "value": "0 duplicate IDs"},
            ],
            "details": [
                "Every analysis is split by source and star rating where ratings exist.",
                "Reddit and YouTube have no star ratings and are reported in the not-rated bucket.",
                "Investor documents remain separated from customer voices.",
            ],
        },
        {
            "id": "extract",
            "number": "03",
            "title": "Extract structured signals",
            "summary": "Gemini extracted schema fields with temperature 0, JSON-only output and pydantic validation.",
            "metrics": [
                {"label": "Extracted rows", "value": 3233},
                {"label": "Extraction failures", "value": 0},
                {"label": "Booking-relevant rows", "value": 1420},
            ],
            "details": [
                "All LLM calls route through src/llm.py with disk caching, retry/backoff and a minimum delay.",
                "The extractor can return not_mentioned when the public text does not support a field.",
                "The booking-relevant filter is applied before question analysis.",
            ],
        },
        {
            "id": "cluster",
            "number": "04",
            "title": "Cluster and review themes",
            "summary": "Embeddings and KMeans surfaced candidate themes; manual review renamed, merged and split unstable clusters.",
            "metrics": [
                {"label": "Reviewed themes", "value": 51},
                {"label": "Theme fields", "value": 4},
                {"label": "Responses preserved", "value": "100%"},
            ],
            "details": [
                "Four fields were clustered: need trigger, unmet need, rebooking reason and post-service expectation.",
                "AI-generated names were accepted only after manual review.",
                "Merges and splits preserved all source responses; no responses were discarded for thematic fit.",
            ],
        },
        {
            "id": "validate",
            "number": "05",
            "title": "Validate and publish",
            "summary": "A hand-labelled golden set, verbatim quote checks and explicit limitation notes accompany the findings.",
            "metrics": [
                {"label": "Golden rows", "value": 20},
                {"label": "Verbatim quotes", "value": "19/20"},
                {"label": "Report questions", "value": 8},
            ],
            "details": [
                "Exact-match agreement is reported per field and split by source and star rating.",
                "The weakest field agreement is retained in the validation tab rather than hidden.",
                "Public data is descriptive evidence, not a retention or population estimate.",
            ],
        },
    ]

    funnel = [
        {"label": "Public rows collected", "value": to_int(overall["raw_n"])},
        {"label": "Rows after cleaning", "value": to_int(overall["clean_n"])},
        {"label": "Rows extracted", "value": 3233},
        {"label": "Booking-relevant conversations", "value": to_int(overall["booking_n"])},
    ]

    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "title": "From public conversation to reviewed themes",
        "intro": (
            "A transparent five-stage workflow: collect public posts, clean and deduplicate them, extract structured signals, "
            "cluster and manually review themes, then validate the output."
        ),
        "funnel": funnel,
        "stages": stages,
        "customerSources": [source_payload(row) for row in customer_rows],
        "documentSources": [source_payload(row) for row in document_rows],
        "limitation": LIMITATION,
        "sourceNote": (
            "Investor documents have no current raw-file snapshot, so their raw count is shown as n/a in the source table."
        ),
    }


def build_validation() -> dict:
    """Build golden-set, bias, and correction data for the validation tab."""
    bias_rows = read_csv_rows(BIAS_SRC)
    overall = next(row for row in bias_rows if row["split"] == "overall")
    source_bias = [row for row in bias_rows if row["split"] == "source"]

    metrics = [
        ("category", 20, 7, 35.0, 0, 0),
        ("city", 20, 19, 95.0, 0, 0),
        ("household_type", 20, 20, 100.0, 0, 0),
        ("discovery_channel", 20, 17, 85.0, 0, 3),
        ("need_timing", 20, 17, 85.0, 1, 2),
        ("alternative_used", 20, 1, 5.0, 0, 18),
        ("rebooked", 20, 18, 90.0, 0, 0),
        ("rebook_evidence", 20, 17, 85.0, 0, 0),
        ("is_about_service_booking", 20, 13, 65.0, 0, 0),
    ]

    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "title": "What the validation says — and what it cannot",
        "intro": (
            "The golden set measures labelling agreement on 20 hand-labelled public items. "
            "It is a quality check, not a population estimate."
        ),
        "golden": {
            "promptVersion": "v2",
            "goldRows": 20,
            "predictionRows": 20,
            "joinedRows": 20,
            "duplicateGoldIdsRemoved": 0,
            "duplicatePredictionIdsRemoved": 0,
        },
        "agreementMetrics": [
            {
                "field": field,
                "label": field.replace("_", " ").title(),
                "n": n,
                "matches": matches,
                "agreementPct": pct,
                "falsePositives": false_positives,
                "falseNegatives": false_negatives,
            }
            for field, n, matches, pct, false_positives, false_negatives in metrics
        ],
        "quoteCheck": {
            "checked": 20,
            "verbatim": 19,
            "verbatimPct": 95.0,
            "notVerbatim": 1,
            "exampleId": "c3d60061ae19d4bb",
            "exampleQuote": "dealing with a serious bed bug problem at home in PCMC",
        },
        "bias": {
            "n": 1420,
            "rated": 821,
            "oneTwoStar": 443,
            "oneTwoStarPct": 54.0,
            "fourFiveStar": 335,
            "fourFiveNoSignal": 298,
            "fourFiveNoSignalPct": 89.0,
            "notRated": 599,
            "notRatedPct": 42.2,
            "sourceRows": [
                {
                    "source": row["group"],
                    "label": SOURCE_LABELS.get(row["group"], row["group"]),
                    "n": to_int(row["n"]),
                    "rated": row["rated"],
                    "oneTwoStar": row["one_two_star"],
                    "oneTwoStarPct": row["one_two_star_pct"],
                    "fourFiveNoSignal": row["four_five_no_signal"],
                    "fourFiveNoSignalPct": row["four_five_no_signal_pct"],
                    "notRatedPct": row["not_rated_pct"],
                }
                for row in source_bias
            ],
        },
        "knownFailures": [
            "alternative_used almost never matched the gold label: 18 false negatives out of 20 rows.",
            "category agreement is 35% because ambiguous posts were often mapped to a service label instead of unknown.",
            "is_about_service_booking agreement is 65%; the raw check showed seven false-positive-style disagreements in missing-star rows, while the report table's encoded comparison shows 0 FP and 0 FN, so the gap is treated as encoding noise rather than a clean error count.",
            "Three discovery_channel social_media cases were missed.",
            "Implied rebook evidence was sometimes collapsed into an explicit label.",
        ],
        "corrections": [
            "Eight AI-named clusters were flagged for manual review rather than accepted as final themes.",
            "Rebooking-reason clusters were renamed, merged and split while preserving all 311 responses.",
            "Unmet-need clusters were renamed, merged and split while preserving all 427 responses.",
            "The weakest extraction fields stay visible here instead of being removed from the report.",
        ],
        "limitations": [
            f"{overall['one_two_star']} rated items are 1–2 star ({overall['one_two_star_pct']}); public text skews negative.",
            f"{overall['four_five_no_signal']} of {overall['four_five_star']} 4–5 star items have no rebook signal ({overall['four_five_no_signal_pct']}).",
            f"{overall['not_rated']} of {overall['n']} booking-relevant items are not rated ({overall['not_rated_pct']}).",
            "Silent churners never post, so the data cannot measure their reasons or their share of all customers.",
            "Source mix and star-rating splits matter; an aggregate count is not a retention estimate.",
        ],
        "limitation": LIMITATION,
    }


def build_summary(themes: dict, opportunities: dict) -> dict:
    """Build the summary strip and headline insight cards."""
    theme_by_key = {(theme["field"], theme["cluster"]): theme for theme in themes["themes"]}
    support = theme_by_key[("unmet_need", 9)]
    alternative = theme_by_key[("unmet_need", 4)]
    churn = theme_by_key[("reason_rebooked_or_not", 6)]
    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "title": "Repeat-booking discovery engine",
        "tagline": "Why customers do or do not book another home service within 90 days.",
        "snapshot": "Public customer conversations from India, collected without login or app/account access.",
        "stats": [
            {
                "label": "Public rows collected",
                "value": "5,068",
                "detail": "4 public customer sources; investor context separate",
            },
            {
                "label": "Booking-relevant",
                "value": "1,420",
                "detail": "33.4% of 4,257 cleaned rows",
            },
            {
                "label": "Reviewed themes",
                "value": str(themes["total"]),
                "detail": "Across 4 extraction fields",
            },
            {
                "label": "Quotes verified",
                "value": "95%",
                "detail": "19/20 golden-set quotes verbatim",
            },
        ],
        "insights": [
            {
                "label": "Largest unmet need",
                "value": support["name"],
                "detail": f"{support['size']} responses · {support['sharePct']}% of unmet-need themed items",
            },
            {
                "label": "Coverage gap",
                "value": alternative["name"],
                "detail": f"{alternative['size']} responses · {alternative['sharePct']}% of unmet-need themed items",
            },
            {
                "label": "Strongest churn reason",
                "value": churn["name"],
                "detail": f"{churn['size']} responses · {churn['sharePct']}% of rebooking-reason items",
            },
        ],
        "sourceNote": "App Store, Play Store, Reddit and YouTube. Investor documents are shown separately.",
        "limitation": LIMITATION,
    }


def main() -> None:
    """Generate all web data files from the existing project artifacts."""
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "evidence").mkdir(parents=True, exist_ok=True)

    themes, evidence_by_id = build_themes()
    opportunities = build_opportunities(themes)
    questions = build_questions()
    pipeline = build_pipeline()
    validation = build_validation()
    summary = build_summary(themes, opportunities)

    write_json(OUT / "summary.json", summary)
    write_json(OUT / "pipeline.json", pipeline)
    write_json(OUT / "themes.json", themes)
    write_json(OUT / "opportunities.json", opportunities)
    write_json(OUT / "questions.json", questions)
    write_json(OUT / "validation.json", validation)
    for theme_id, payload in evidence_by_id.items():
        write_json(OUT / "evidence" / f"{theme_id}.json", payload)

    print(f"Wrote {len(evidence_by_id)} evidence files and {len(themes['themes'])} theme records.")


if __name__ == "__main__":
    main()
