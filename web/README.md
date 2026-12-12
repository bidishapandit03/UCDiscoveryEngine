# Repeat-booking discovery web app

Next.js App Router app for the Urban Company public-data research project. It
deploys on Vercel and reads only the JSON snapshot in `web/public/data`.

## Local development

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:3000`.

## Build

```bash
cd web
npm run build
npm start
```

`npm run build` first runs `scripts/check-data.mjs`. The build fails if a required
root JSON file is missing, malformed, or if `summary.json` contains a null value.
It also verifies that every evidence file referenced by `themes.json` exists.

## Data contract

Required files under `web/public/data`:

```text
summary.json
pipeline.json
themes.json
opportunities.json
questions.json
validation.json
evidence/<theme_id>.json
```

The app never reads from `src/` or `data/` at runtime. If a file is missing or
malformed, the affected section shows a visible `data unavailable` message
instead of inventing defaults.

## Refresh the snapshot

From the repository root, with the Python virtual environment present:

```bash
.venv/bin/python web/scripts/export_data.py
cd web
npm run build
```

The exporter reads the existing artifacts in `data/extracted/` and
`evidence/`, then rewrites `web/public/data/`. It does not modify `src/` or the
source analysis artifacts. Re-run the export whenever themes, questions,
validation output or pipeline evidence changes.

## Environment

Set the evidence-log URL in Vercel (or `.env.local`) when you want the validation
tab to show an audit-trail link:

```bash
NEXT_PUBLIC_EVIDENCE_LOG_URL=https://...
```

If the variable is empty, the link section is hidden.

## Vercel

- Set the project root directory to `web`.
- Build command: `npm run build`.
- Output is handled by Next.js; no static export is needed.
- Add `NEXT_PUBLIC_EVIDENCE_LOG_URL` in Project Settings → Environment Variables
  if an evidence log is published.
