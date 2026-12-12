# Golden evaluation

- prompt_version: `v2`
- gold rows: 20
- prediction rows: 20
- joined rows: 20
- duplicate gold ids removed: 0
- duplicate prediction ids removed: 0

> Public posts over-represent bad experiences, and silent churners leave no trace. Treat these scores as labelling agreement on this golden set, not as population estimates.

## Exact-match agreement

False positives mean the model gave a value where the gold label is `not_mentioned`/`none` (for `is_about_service_booking`, gold false vs prediction true). False negatives are the reverse.

| Field | N | Matches | Agreement % | False positives | False negatives |
|---|---|---|---|---|---|
| category | 20 | 7 | 35.0% | 0 | 0 |
| city | 20 | 19 | 95.0% | 0 | 0 |
| household_type | 20 | 20 | 100.0% | 0 | 0 |
| discovery_channel | 20 | 17 | 85.0% | 0 | 3 |
| need_timing | 20 | 17 | 85.0% | 1 | 2 |
| alternative_used | 20 | 1 | 5.0% | 0 | 18 |
| rebooked | 20 | 18 | 90.0% | 0 | 0 |
| rebook_evidence | 20 | 17 | 85.0% | 0 | 0 |
| is_about_service_booking | 20 | 13 | 65.0% | 0 | 0 |

## Mismatch confusion by field

### category

| Gold | Prediction | Count |
|---|---|---|
| unknown | other | 4 |
| unknown | ac_service | 3 |
| unknown | salon | 2 |
| deep_clean | pest_control | 1 |
| other | unknown | 1 |
| plumbing | appliance_repair | 1 |
| unknown | appliance_repair | 1 |

### city

| Gold | Prediction | Count |
|---|---|---|
| Pune | PCMC | 1 |

### household_type

_No mismatches._

### discovery_channel

| Gold | Prediction | Count |
|---|---|---|
| social_media | not_mentioned | 3 |

### need_timing

| Gold | Prediction | Count |
|---|---|---|
| reactive_breakdown | not_mentioned | 2 |
| not_mentioned | reactive_breakdown | 1 |

### alternative_used

| Gold | Prediction | Count |
|---|---|---|
| unknown | not_mentioned | 14 |
| local_provider | not_mentioned | 4 |
| unknown | other_app | 1 |

### rebooked

| Gold | Prediction | Count |
|---|---|---|
| yes | unclear | 2 |

### rebook_evidence

| Gold | Prediction | Count |
|---|---|---|
| implied_churn | explicit_no | 1 |
| implied_loyal | explicit_no | 1 |
| implied_loyal | explicit_yes | 1 |

### is_about_service_booking

| Gold | Prediction | Count |
|---|---|---|
| FALSE | true | 7 |

## Agreement by source

| Field | Source | N | Matches | Agreement % |
|---|---|---|---|---|
| category | app_store | 4 | 2 | 50.0% |
| category | play_store | 6 | 4 | 66.7% |
| category | reddit | 4 | 0 | 0.0% |
| category | youtube | 6 | 1 | 16.7% |
| city | app_store | 4 | 4 | 100.0% |
| city | play_store | 6 | 6 | 100.0% |
| city | reddit | 4 | 3 | 75.0% |
| city | youtube | 6 | 6 | 100.0% |
| household_type | app_store | 4 | 4 | 100.0% |
| household_type | play_store | 6 | 6 | 100.0% |
| household_type | reddit | 4 | 4 | 100.0% |
| household_type | youtube | 6 | 6 | 100.0% |
| discovery_channel | app_store | 4 | 4 | 100.0% |
| discovery_channel | play_store | 6 | 6 | 100.0% |
| discovery_channel | reddit | 4 | 2 | 50.0% |
| discovery_channel | youtube | 6 | 5 | 83.3% |
| need_timing | app_store | 4 | 4 | 100.0% |
| need_timing | play_store | 6 | 5 | 83.3% |
| need_timing | reddit | 4 | 3 | 75.0% |
| need_timing | youtube | 6 | 5 | 83.3% |
| alternative_used | app_store | 4 | 1 | 25.0% |
| alternative_used | play_store | 6 | 0 | 0.0% |
| alternative_used | reddit | 4 | 0 | 0.0% |
| alternative_used | youtube | 6 | 0 | 0.0% |
| rebooked | app_store | 4 | 3 | 75.0% |
| rebooked | play_store | 6 | 5 | 83.3% |
| rebooked | reddit | 4 | 4 | 100.0% |
| rebooked | youtube | 6 | 6 | 100.0% |
| rebook_evidence | app_store | 4 | 4 | 100.0% |
| rebook_evidence | play_store | 6 | 3 | 50.0% |
| rebook_evidence | reddit | 4 | 4 | 100.0% |
| rebook_evidence | youtube | 6 | 6 | 100.0% |
| is_about_service_booking | app_store | 4 | 2 | 50.0% |
| is_about_service_booking | play_store | 6 | 4 | 66.7% |
| is_about_service_booking | reddit | 4 | 3 | 75.0% |
| is_about_service_booking | youtube | 6 | 4 | 66.7% |

## Agreement by star rating

Star-rating splits use the gold rating when present and fall back to the cleaned prediction rating.

| Field | Star rating | N | Matches | Agreement % |
|---|---|---|---|---|
| category | (missing) | 10 | 1 | 10.0% |
| category | 1.0 | 2 | 1 | 50.0% |
| category | 2.0 | 2 | 2 | 100.0% |
| category | 3.0 | 2 | 2 | 100.0% |
| category | 4.0 | 2 | 0 | 0.0% |
| category | 5.0 | 2 | 1 | 50.0% |
| city | (missing) | 10 | 9 | 90.0% |
| city | 1.0 | 2 | 2 | 100.0% |
| city | 2.0 | 2 | 2 | 100.0% |
| city | 3.0 | 2 | 2 | 100.0% |
| city | 4.0 | 2 | 2 | 100.0% |
| city | 5.0 | 2 | 2 | 100.0% |
| household_type | (missing) | 10 | 10 | 100.0% |
| household_type | 1.0 | 2 | 2 | 100.0% |
| household_type | 2.0 | 2 | 2 | 100.0% |
| household_type | 3.0 | 2 | 2 | 100.0% |
| household_type | 4.0 | 2 | 2 | 100.0% |
| household_type | 5.0 | 2 | 2 | 100.0% |
| discovery_channel | (missing) | 10 | 7 | 70.0% |
| discovery_channel | 1.0 | 2 | 2 | 100.0% |
| discovery_channel | 2.0 | 2 | 2 | 100.0% |
| discovery_channel | 3.0 | 2 | 2 | 100.0% |
| discovery_channel | 4.0 | 2 | 2 | 100.0% |
| discovery_channel | 5.0 | 2 | 2 | 100.0% |
| need_timing | (missing) | 10 | 8 | 80.0% |
| need_timing | 1.0 | 2 | 1 | 50.0% |
| need_timing | 2.0 | 2 | 2 | 100.0% |
| need_timing | 3.0 | 2 | 2 | 100.0% |
| need_timing | 4.0 | 2 | 2 | 100.0% |
| need_timing | 5.0 | 2 | 2 | 100.0% |
| alternative_used | (missing) | 10 | 0 | 0.0% |
| alternative_used | 1.0 | 2 | 1 | 50.0% |
| alternative_used | 2.0 | 2 | 0 | 0.0% |
| alternative_used | 3.0 | 2 | 0 | 0.0% |
| alternative_used | 4.0 | 2 | 0 | 0.0% |
| alternative_used | 5.0 | 2 | 0 | 0.0% |
| rebooked | (missing) | 10 | 10 | 100.0% |
| rebooked | 1.0 | 2 | 1 | 50.0% |
| rebooked | 2.0 | 2 | 2 | 100.0% |
| rebooked | 3.0 | 2 | 2 | 100.0% |
| rebooked | 4.0 | 2 | 1 | 50.0% |
| rebooked | 5.0 | 2 | 2 | 100.0% |
| rebook_evidence | (missing) | 10 | 10 | 100.0% |
| rebook_evidence | 1.0 | 2 | 1 | 50.0% |
| rebook_evidence | 2.0 | 2 | 1 | 50.0% |
| rebook_evidence | 3.0 | 2 | 2 | 100.0% |
| rebook_evidence | 4.0 | 2 | 2 | 100.0% |
| rebook_evidence | 5.0 | 2 | 1 | 50.0% |
| is_about_service_booking | (missing) | 10 | 7 | 70.0% |
| is_about_service_booking | 1.0 | 2 | 2 | 100.0% |
| is_about_service_booking | 2.0 | 2 | 1 | 50.0% |
| is_about_service_booking | 3.0 | 2 | 0 | 0.0% |
| is_about_service_booking | 4.0 | 2 | 1 | 50.0% |
| is_about_service_booking | 5.0 | 2 | 2 | 100.0% |

## Evidence quote verbatim check

| Metric | Value |
|---|---|
| Checked | 20 |
| Verbatim | 19 |
| Verbatim % | 95.0% |
| Not verbatim | 1 |

| ID | Prediction quote |
|---|---|
| c3d60061ae19d4bb | dealing with a serious bed bug problem at home in PCMC |

## Free-text review

Not scored yet. Fill `/Users/bidishapandit/PM Resources/UrbanCompany/data/golden/freetext_review.csv` and rerun with `--freetext-scored`.
