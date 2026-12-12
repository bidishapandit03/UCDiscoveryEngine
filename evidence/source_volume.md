# Source volume

Raw rows come from JSONL files currently present in `data/raw`; `raw_n=0` means no current raw file for that source.
Booking rows use extracted items after dropping `is_about_service_booking=false`; counts are shown as `numerator / denominator`.
Public posts over-represent bad experiences, and silent churners leave no trace. Treat every count as descriptive evidence from public text, not as a retention estimate.

| split | group | raw_n | clean_n | clean_of_raw | clean_pct | booking_n | booking_of_clean | booking_pct |
|---|---|---|---|---|---|---|---|---|
| overall | all | 5068 | 4257 | 4257 / 5068 | 84.0% | 1420 | 1420 / 4257 | 33.4% |
| source | app_store | 500 | 372 | 372 / 500 | 74.4% | 328 | 328 / 372 | 88.2% |
| source | earnings_call | 0 | 498 | 498 / 0 | n/a | 0 | 0 / 498 | 0.0% |
| source | play_store | 1000 | 548 | 548 / 1000 | 54.8% | 493 | 493 / 548 | 90.0% |
| source | reddit | 397 | 284 | 284 / 397 | 71.5% | 165 | 165 / 284 | 58.1% |
| source | shareholder_letter | 0 | 526 | 526 / 0 | n/a | 0 | 0 / 526 | 0.0% |
| source | youtube | 3171 | 2029 | 2029 / 3171 | 64.0% | 434 | 434 / 2029 | 21.4% |
| star_rating | 1 | 496 | 457 | 457 / 496 | 92.1% | 407 | 407 / 457 | 89.1% |
| star_rating | 2 | 49 | 43 | 43 / 49 | 87.8% | 36 | 36 / 43 | 83.7% |
| star_rating | 3 | 62 | 51 | 51 / 62 | 82.3% | 43 | 43 / 51 | 84.3% |
| star_rating | 4 | 101 | 61 | 61 / 101 | 60.4% | 52 | 52 / 61 | 85.2% |
| star_rating | 5 | 792 | 308 | 308 / 792 | 38.9% | 283 | 283 / 308 | 91.9% |
| star_rating | not_rated | 3568 | 3337 | 3337 / 3568 | 93.5% | 599 | 599 / 3337 | 18.0% |
