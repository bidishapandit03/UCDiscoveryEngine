# Signal rate

Denominator is booking-relevant items in the group after dropping `is_about_service_booking=false`; raw scraped rows are excluded.
Each numerator is the number of items where that field is present, shown as `present / denominator`; rare fields are not described as shares of all collected items.
Public posts over-represent bad experiences, and silent churners leave no trace. Treat every count as descriptive evidence from public text, not as a retention estimate.

| split | group | denominator_n | rebook_evidence_count | need_trigger_count | alternative_used_count | household_type_count | discovery_channel_count | rebook_evidence_pct | need_trigger_pct | alternative_used_pct | household_type_pct | discovery_channel_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| overall | all | 1420 | 352 / 1420 | 462 / 1420 | 140 / 1420 | 45 / 1420 | 7 / 1420 | 24.8% | 32.5% | 9.9% | 3.2% | 0.5% |
| source | app_store | 328 | 128 / 328 | 90 / 328 | 30 / 328 | 4 / 328 | 2 / 328 | 39.0% | 27.4% | 9.1% | 1.2% | 0.6% |
| source | play_store | 493 | 139 / 493 | 114 / 493 | 31 / 493 | 6 / 493 | 0 / 493 | 28.2% | 23.1% | 6.3% | 1.2% | 0.0% |
| source | reddit | 165 | 42 / 165 | 92 / 165 | 58 / 165 | 23 / 165 | 3 / 165 | 25.5% | 55.8% | 35.2% | 13.9% | 1.8% |
| source | youtube | 434 | 43 / 434 | 166 / 434 | 21 / 434 | 12 / 434 | 2 / 434 | 9.9% | 38.2% | 4.8% | 2.8% | 0.5% |
| star_rating | 1 | 407 | 217 / 407 | 160 / 407 | 46 / 407 | 6 / 407 | 2 / 407 | 53.3% | 39.3% | 11.3% | 1.5% | 0.5% |
| star_rating | 2 | 36 | 8 / 36 | 9 / 36 | 3 / 36 | 0 / 36 | 0 / 36 | 22.2% | 25.0% | 8.3% | 0.0% | 0.0% |
| star_rating | 3 | 43 | 5 / 43 | 9 / 43 | 3 / 43 | 0 / 43 | 0 / 43 | 11.6% | 20.9% | 7.0% | 0.0% | 0.0% |
| star_rating | 4 | 52 | 5 / 52 | 9 / 52 | 2 / 52 | 0 / 52 | 0 / 52 | 9.6% | 17.3% | 3.8% | 0.0% | 0.0% |
| star_rating | 5 | 283 | 32 / 283 | 17 / 283 | 7 / 283 | 4 / 283 | 0 / 283 | 11.3% | 6.0% | 2.5% | 1.4% | 0.0% |
| star_rating | not_rated | 599 | 85 / 599 | 258 / 599 | 79 / 599 | 35 / 599 | 5 / 599 | 14.2% | 43.1% | 13.2% | 5.8% | 0.8% |
