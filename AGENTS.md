# AGENTS.md

# Project: Urban Company discovery engine

Goal: analyse public customer conversations about home services in India
to find why customers do or don't book another service within 90 days
of a completed booking, even when nothing went wrong.

Constraints:
- Only publicly accessible sources. No logged-in scraping, no scraping
  the Urban Company app or account pages. Respect each site's terms.
- Only free tools and free API tiers.
- Do not store personal data (names, phone numbers, addresses). Strip
  usernames/handles at ingest.
- Public data over-represents bad experiences, and silent churners leave
  no trace. Every analysis must report results split by star rating and
  source, and must flag this limitation.

Stack: Python 3.11, pandas, scikit-learn, Gemini API (official
`google-genai` SDK), Streamlit. No vector database unless explicitly asked.
Conventions:
- schema.py is the single source of truth for extracted fields.
- All LLM calls go through src/llm.py: temperature 0, JSON-only output,
  validated with pydantic, cached on disk by hash of
  (provider + prompt_version + model + prompt_hash + text), where prompt_hash
  covers extract_system.txt + guidelines.md + examples.json; retry with
  exponential backoff on rate limit errors (429), and a small sleep between calls.
- Gemini free-tier limits are project-specific; send only public, stripped
  text and check AI Studio before large runs.
- Allow "not_mentioned" for any field the text does not support.
- Keep functions small and add a docstring to each.
## Project structure
uc-discovery-engine/
├── AGENTS.md
├── .env                   # keys, never commit
├── requirements.txt
├── data/
│   ├── raw/               # one jsonl per source
│   ├── clean/             # deduped, normalised (all.parquet)
│   ├── extracted/         # LLM output (items.jsonl, themes.json)
│   └── golden/            # my 20 hand-labelled items
├── prompts/
│   ├── extract_system.txt
│   ├── guidelines.md
│   ├── examples.json
│   └── theme_naming.txt
├── src/
│   ├── collect/           # one script per source
│   ├── clean.py
│   ├── schema.py          # single source of truth for fields
│   ├── llm.py             # all LLM calls go through here
│   ├── extract.py
│   ├── cluster.py
│   ├── analyze.py
│   └── evaluate.py
├── app/streamlit_app.py
└── evidence/evidence_log.md

Rules: put new code in the folder that matches its job. Don't create
files outside this structure without asking. Don't call any LLM provider
from anywhere except src/llm.py.
