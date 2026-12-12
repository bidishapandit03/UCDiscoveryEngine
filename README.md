# UrbanCompany

Discovery engine for analysing public customer conversations about home services in India.

## Setup

Requires Python 3.11. The system `python3` is older; use the uv-managed
`python3.11` (`~/.local/bin/python3.11`, add `~/.local/bin` to PATH if needed).

1. Create and activate a virtual environment:

   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Create a `.env` file in the project root. It is excluded from git. For Gemini:

   ```env
   LLM_PROVIDER=gemini
   LLM_MODEL=gemini-3.5-flash-lite
   GEMINI_API_KEY=your_key_here
   GEMINI_MIN_DELAY_SECONDS=2
   ```

   Check your project's free-tier limits in Google AI Studio before large runs.

## Pipeline

Clean collected raw sources:

```bash
python -m src.clean
```

Create the deterministic 20-item golden sample:

```bash
python -m src.make_golden_sample
```

Extract labels with Gemini:

```bash
python -m src.extract --limit 1
python -m src.extract --ids-file data/golden/ids.csv --out data/extracted/golden_gemini_v3.jsonl
```

Evaluate after filling `data/golden/golden_labelled.csv`:

```bash
python -m src.evaluate \
  --gold data/golden/golden_labelled.csv \
  --pred data/extracted/golden_gemini_v3.jsonl \
  --review data/golden/freetext_review.csv \
  --report evidence/golden_report_gemini_v3.md
```

All LLM calls go through `src/llm.py`; do not call Gemini or any other
provider directly from collectors, cleaners, or analysis scripts.
