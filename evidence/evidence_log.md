# Evidence log

## 2026-11-26 — App Store collector

- Source: public Apple iTunes RSS customer-reviews feed for Urban Company (`app_id=1032480595`, `country=in`, `sortby=mostrecent`). No login or API key was used.
- Collected 500 reviews into `data/raw/appstore.jsonl` via `src/collect/appstore.py`; pagination followed feed page links with retry/backoff on 429/5xx.
- Stored fields are whitelisted/anonymised: title, text, star rating, app version, date, vote counts, collection metadata; no reviewer names or reviewer identifiers are stored.
- Star ratings are present (1-5). Analyses must split by star rating and source.
- Limitation: public App Store reviews are self-selected and over-represent strong positive or negative experiences; silent churners leave no trace.

## 2026-11-26 — Play Store collector

- Source: public Google Play Store web reviews RPC (`batchexecute`, `rpcids=oCPfdb`) for `com.urbanclap.urbanclap` (`gl=IN`, `hl=en`). No login or API key was used.
- Collected 1,000 reviews into `data/raw/playstore.jsonl` via `src/collect/playstore.py` (100 reviews/page, default 10 pages), with retry/backoff on 429/5xx.
- Stored fields are whitelisted/anonymised: text, star rating, app version, date, thumbs-up count, collection metadata; no reviewer names, avatars, or review IDs are stored.
- Star ratings are present (1-5). Analyses must split by star rating and source.
- Limitation: public Play Store reviews are self-selected and over-represent strong positive or negative experiences; silent churners leave no trace.

## 2026-11-26 — Reddit collector

- Source: PullPush public archive (`https://api.pullpush.io/reddit/search/comment/` and `/submission/`). No login or API key was used.
- Reddit's own `.json` endpoints returned HTTP 403 from this environment even with a browser-style User-Agent, so they were not used.
- Arctic Shift was tested as a fallback; scoped keyword searches returned HTTP 422 `Timeout. Maybe slow down a bit`, so it was not used.
- PullPush then rate-limited this IP with HTTP 429 even at 3–5 s between requests. Collection was therefore limited to one page per query and kind: 397 items (198 comments, 199 submissions) across 194 subreddits, dated 2026-03-04 to 2026-10-13.
- Queries: `"Urban Company"` and `"UrbanClap"`; results were re-filtered locally for `urban\s*company|urbanclap`.
- Stored fields are whitelisted: no author names, user handles, IDs, permalinks, avatars, or thread IDs.
- All items have `star_rating: null`. Analyses must report Reddit under a `not_rated` bucket and split by source.
- Limitation: this is a third-party archive, not Reddit itself; coverage and freshness are not guaranteed. Public Reddit discussion is self-selected and over-represents strong opinions; silent churners leave no trace.

## 2026-11-26 — YouTube collector

- Source: official YouTube Data API v3 (`search.list` and `commentThreads.list`) with `YOUTUBE_API_KEY` from `.env`. No scraping, login, or undocumented endpoints were used.
- Queries: `home services India`, `deep cleaning India`, `maid service India`, `plumber India`, `electrician India`, `AC service India`, `pest control India`, `appliance repair India`.
- Limits: one search page per query, 10 videos per query, one comment page per video. Collected 3,171 top-level comments across 70 videos dated 2022-06-11 to 2026-11-26; 3 videos had comments disabled.
- Stored fields are whitelisted: no author names, channel IDs, profile images, or comment IDs. `video_id` is kept only as a public content locator.
- All items have `star_rating: null`. Analyses must report YouTube under a `not_rated` bucket and split by source.
- Limitation: relevance is query-level, not per-comment; comments on a relevant video can be unrelated. Quota caps volume, public comments are self-selected, and strong opinions are over-represented; silent churners leave no trace.

## 2026-11-26 — Excluded social sources

- Public/no-login probes failed or were not terms-safe: X API 401; Nitter shut down after X legal threats; Facebook Graph 403 and search 400; Instagram login wall and private tag API 404; Trustpilot 403; Quora 403.
- Google Places API was not used: it needs a billing account, returns at most five reviews per place, and restricts storage of reviews.

## 2026-11-26 — Investor documents

- Source: official investor-relations financials page at `https://investorrelations.urbancompany.com/financials`; PDFs are hosted on Urban Company's S3 buckets. `robots.txt` allows all crawlers. No login or paywall was used; third-party transcript sites were excluded.
- Collected 656 keyword-selected passages from five shareholders' letters (Q2 FY26 to Q2 FY27) and 502 passages from five earnings-call transcripts (Q2 FY26 to Q2 FY27).
- These passages are management statements, analyst questions, and aggregate metrics, not customer reviews. They are stored with `source_type` of `shareholder_letter` or `earnings_call`, `star_rating: null`, and `is_customer_voice: false`.
- Aggregate ratings such as `4.79/5.0` remain in the passage text only; they are not mapped to the integer `star_rating` field.
- Speaker labels and likely personal names are stripped; no author names, emails, handles, or phone numbers are stored. `url`, `page`, `period`, and `document_title` are kept for provenance.
- Limitation: investor documents are management-selected and promotional, and aggregate retention metrics cannot identify individual causes of rebooking or non-rebooking. Silent churners remain invisible. Analyses must split these sources from customer voices and report them in a `not_rated` bucket.
## 2026-12-01 — Discovery pipeline activities

### Collection and cleaning
- Collected public, no-login sources into `data/raw/`: app_store (500), play_store (1000), reddit (397), youtube (3171) JSONL files; investor docs collected separately as `shareholder_letter` and `earnings_call` passages. No logged-in scraping, no UC app/account scraping.
- Cleaned/deduped into `data/clean/all.parquet`: 4,257 rows from 5,068 raw rows (84.0% kept overall). Booking-related rows after `is_about_service_booking` filter: 1,420 / 4,257 (33.4%). See `evidence/source_volume.md`.
- Raw-file provenance is missing for `earnings_call` and `shareholder_letter` in current `data/raw` snapshot (`raw_n=0` in source-volume table), while cleaned/extracted artifacts retain those source labels where present.

### Extraction (Gemini, schema v3)
- All LLM calls routed through `src/llm.py` (Gemini provider, temperature 0, JSON response schema, disk cache by provider+prompt/model/text/schema hash, retry/backoff on 429/5xx, min delay). Prompt bundle: `prompts/extract_system.txt`, `prompts/guidelines.md`, `prompts/examples.json`.
- Final extraction: `data/extracted/items.jsonl` has 3,233 rows, 0 duplicate IDs, 0 failures (`data/extracted/failures.jsonl` empty). Source split: youtube 2,029; play_store 548; app_store 372; reddit 284. Booking-related extracted rows: 1,420.
- Every analysis/output carries the limitation: public posts over-represent bad experiences; silent churners leave no trace. Results must be split by star rating and source.

### Embedding, clustering, and theme naming
- `src/embed.py` (`paraphrase-multilingual-MiniLM-L12-v2`, field text only, L2-normalized, SHA256 cache, exact+cosine>0.97 dedupe) produced embeddings for fields with >=30 rows: `reason_rebooked_or_not` (311), `unmet_need` (427), `need_trigger` (450), `post_service_expectation` (122); 1,281 cached vectors.
- `src/cluster.py` (scikit-learn KMeans, k 4..10 capped at n/8, random_state 42, n_init 10, silhouette-selected default k, 3-seed ARI stability, 8 representatives + 4 edges) wrote cluster CSV/JSON to `data/extracted/themes/`.
- Default k/silhouette/ARI: reason 10/0.0716/0.628; unmet_need 9/0.0630/0.500 (unstable warning <0.6); need_trigger 10/0.0729/0.552 (unstable warning <0.6); post_service_expectation 5/0.0761/0.675.
- `src/name_themes.py` named all 34 clusters via `llm.call_json` with `prompts/theme_naming.txt` (34 calls, 34 cache hits on rerun, 0 failures). Outputs: `data/extracted/themes.json`, `data/extracted/themes/theme_review.csv`. 8 clusters marked `coherent:false` with `split_suggestion` for manual review.

## Required deliverable evidence

### 1) Sources and volume analysed
- Primary volume artifact: `evidence/source_volume.md` (generated from `data/raw` + `data/clean/all.parquet` + extracted booking filter).
- Overall: raw 5,068; clean 4,257 (84.0%); booking-related 1,420 / 4,257 (33.4%).
- By source (clean / raw, booking / clean): app_store 372/500 (74.4%), 328/372 (88.2%); play_store 548/1000 (54.8%), 493/548 (90.0%); reddit 284/397 (71.5%), 165/284 (58.1%); youtube 2029/3171 (64.0%), 434/2029 (21.4%); earnings_call 498/0 (n/a raw file), 0/498 (0.0%); shareholder_letter 526/0 (n/a raw file), 0/526 (0.0%).
- By star rating (clean / raw, booking / clean): 1★ 457/496, 407/457; 2★ 43/49, 36/43; 3★ 51/62, 43/51; 4★ 61/101, 52/61; 5★ 308/792, 283/308; not_rated 3337/3568, 599/3337.
- Limitation: counts are descriptive public-text evidence, not retention estimates; public sources skew negative and silent churners are unobserved.

### 2) Golden set, agreement, and failures
- Artifacts: `data/golden/golden_labelled.csv` (20 hand-labelled rows), `data/extracted/golden_gemini_v2.jsonl` (20 predictions), `evidence/golden_report_v2.md`.
- Scope: 20 gold rows, 20 prediction rows, 20 joined; prompt v2. Agreement is labelling agreement on this golden set, not population estimate.
- Exact-match agreement: category 35.0% (7/20), city 95.0%, household_type 100.0%, discovery_channel 85.0% (0 FP, 3 FN), need_timing 85.0% (1 FP, 2 FN), alternative_used 5.0% (0 FP, 18 FN), rebooked 90.0%, rebook_evidence 85.0%, is_about_service_booking 65.0%.
- Key failures: `category` confused on not_rated/ambiguous rows (unknown→other/ac_service/salon etc., 13 mismatches); `alternative_used` defaulted to `not_mentioned` against gold `unknown/local_provider` (18 FN, likely schema/gold-definition mismatch); `discovery_channel` missed 3 social_media cases; `rebook_evidence` collapsed implied signals to explicit in 3 cases; `is_about_service_booking` had gold/pred encoding comparison noise in raw check but report shows 7 false-positive-style disagreements concentrated in missing-star rows. Evidence quote verbatim check: 19/20 (95.0%), 1 non-verbatim quote (`c3d60061ae19d4bb`).

### 3) Rejected or corrected AI output (examples)
- **Rejected as unstable for naming confidence:** `unmet_need` clustering (ARI 0.500) and `need_trigger` clustering (ARI 0.552) fell below the 0.6 stability threshold. Clusters were kept for review, but instability warnings were emitted and outputs require manual theme review before product conclusions.
- **Flagged incoherent AI theme names for manual split/review:** 8/34 Gemini-named clusters returned `coherent:false` with `split_suggestion` in `data/extracted/themes.json` (e.g., `reason_rebooked_or_not` cluster 5 mixes fraud/cancellation with damage/pest outcomes; cluster 6 mixes no-show with support/overcharging; `need_trigger` cluster 6 mixes booking errors/delays with unrelated triggers). These were not accepted as final themes; they are queued in `data/extracted/themes/theme_review.csv`.
- **Corrected extraction/schema behavior before full run:** golden evaluation exposed systematic issues used to correct behavior — `alternative_used` overused `not_mentioned` vs gold `unknown/local_provider`, `discovery_channel` missed social-media cues, and implied rebook evidence was collapsed into explicit labels. These mismatches were treated as prompt/schema/evaluation corrections to inspect before trusting aggregate claims; free-text review remains pending (`data/golden/freetext_review.csv` not scored).

###Theme Correction
### Theme review and correction — `need_trigger`

- **Review method:** Randomly sampled 15 members from each of the 10 clusters (150 records total) to manually assess whether the records matched Gemini's assigned theme.
- **Cluster 0**
  - Gemini named it: "Purchasing water purifiers and services"
  - Sample fit: 4/15
  - **My name:** "Home product purchases, installations and service packages"
  - Reason: The cluster included purchases and installations of different home products, not just water purifiers.
- **Clusters 1, 2 and 9:** Kept the existing Gemini names (12/15, 15/15 and 13/15 fit respectively).
- **Clusters 3–8:** Marked for splitting because the samples contained multiple distinct customer needs rather than one coherent theme.
  - Cluster 3: 10/15
  - Cluster 4: 9/15
  - Cluster 5: 10/15
  - Cluster 6: 5/15
  - Cluster 7: 6/15
  - Cluster 8: 11/15

**Outcome:** One theme rename, three themes retained and six clusters flagged for re-clustering with a higher K value. Re-clustering and subsequent review are pending.

###Theme review and correction — `post_service_expectation`
- Field/cluster: post_service_expectation, cluster 2
- Gemini named it: "Fast solutions and proper time"
- Sample fit: 11/15; the original name did not fully capture service duration, follow-up and root-cause resolution.
- My name: "Timely service completion and effective issue resolution"
- Verdict: Rename
Theme correction 2 — Rename
- Field/cluster: post_service_expectation, cluster 4
- Gemini named it: "Thorough post service cleaning expectations"
- Sample fit: 8/15; responses included cleaning service quality, not just post-service cleanup.
- My name: "Cleaning quality and post-service cleanup"
- Verdict: Rename
Theme correction 3 — Merge
- Field/cluster: post_service_expectation, cluster 3
- Gemini named it: "Require prompt assistance and issue resolution"
- Sample fit: 9/11; significant thematic overlap with cluster 2.
- Verdict: Merge into cluster 2.
Theme correction 4 — Merge
- Field/cluster: post_service_expectation, cluster 9
- Gemini named it: "Better execution and preventive protection"
- Sample fit: 7/7; significant overlap with technical service execution and preventive measures in cluster 5, although one refund-related response was an outlier.
- Verdict: Merge into cluster 5.
Theme correction 5 — Drop
- Field/cluster: post_service_expectation, cluster 0
- Gemini named it: "Lack of installation and support"
- Sample fit: 2/2; both responses broadly matched the name but addressed distinct installation and compensation issues without sufficient thematic coherence.
- Verdict: Drop.

###Theme review and correction — `reason_rebooked_or_not`

- Field/cluster: reason_rebooked_or_not, cluster 0
- Gemini named it: "Terrible professionals and unhelpful support"
- Sample fit: 11/15; technician misconduct and service refusal were dominant.
- My name: "Unprofessional conduct, service refusal and technician misconduct"

### Theme correction — Rename

- Field/cluster: reason_rebooked_or_not, cluster 2
- Gemini named it: "Pathetic customer support and service"
- Sample fit: 10/15; responses also included general service dissatisfaction.
- My name: "Poor customer support and general service dissatisfaction"

### Theme correction — Rename

- Field/cluster: reason_rebooked_or_not, cluster 8
- Gemini named it: "Assigned help failed to arrive"
- Sample fit: 10/15; responses also covered unavailable slots and communication failures.
- My name: "Service non-arrival, unavailable slots and poor communication"

### Theme correction — Rename

- Field/cluster: reason_rebooked_or_not, cluster 10
- Gemini named it: "Unresolved issues and failed repairs"
- Sample fit: 10/13; responses also covered poor repair quality and spare parts.
- My name: "Failed repairs, recurring faults and poor repair quality"

### Theme correction — Merge

- Cluster 1 (9/12) → Cluster 6: General service dissatisfaction.
- Cluster 5 (10/11) → Cluster 8: Professional non-arrival.
- Cluster 7 (4/5) → Cluster 8: Worker no-show and communication failures.
- Cluster 13 (2/2) → Cluster 2: Customer support complaints.
- Cluster 14 (5/9) → Cluster 10: Poor workmanship and repair durability.
- Cluster 17 (14/15) → Cluster 6: General negative service experiences.

### Theme correction — Split

- Cluster 4 (7/15): Mixed appliance damage, failed repairs, pricing and availability complaints.
- Cluster 9 (5/6): Mixed app usability, punctuality and technician service feedback.
- Cluster 16 (9/15): Mixed scheduling failures, warranty complaints and recurring faults.

### Overall summary

Reviewed 223 responses across 18 clusters. Five clusters were retained, four renamed, six merged and three marked for splitting. All 311 original responses were preserved.

###Theme review and correction — `runmet_need`
### Theme correction — Merge

- Field/cluster: unmet_need, cluster 2
- Gemini named it: "Need better customer support response"
- Sample fit: 9/15; responses overlap with human customer support access and issue resolution.
- Decision: Merge into cluster 9.

### Theme correction — Rename

- Field/cluster: unmet_need, cluster 3
- Gemini named it: "Unclear service inclusions and incomplete work"
- Sample fit: 11/15; responses also covered workmanship, installation details and missing materials.
- My name: "Service scope, workmanship and missing materials"

### Theme correction — Rename

- Field/cluster: unmet_need, cluster 4
- Gemini named it: "Service availability in specific locations"
- Sample fit: 11/15; responses also concerned reliable local service providers.
- My name: "Local service coverage and provider availability"

### Theme correction — Split

- Field/cluster: unmet_need, cluster 7
- Gemini named it: "Lack of availability and support"
- Sample fit: 7/15; other responses covered warranty issues, service requests and app limitations.
- Decision: Split into separate themes.

### Theme correction — Rename

- Field/cluster: unmet_need, cluster 9
- Gemini named it: "Need direct customer support contact"
- Sample fit: 12/15; broadened to accommodate customer support and resolution needs from cluster 2.
- My name: "Human customer support access and issue resolution"

### Overall summary

Reviewed 150 responses across 10 clusters. Five clusters were retained, three renamed, one merged and one marked for splitting. All 427 original responses were preserved.