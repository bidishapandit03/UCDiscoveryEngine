# KPI tree counts

Generated: 2026-12-04T07:20:16.605249+00:00

## Filters

- Items kept: 1392 of 3233
- Excluded not about service booking: 1813
- Excluded InstaHelp mentions: 28

## Summary

| Node | Leaf | Field(s) | n unique | n exclusive | Share of node | Status |
|---|---|---|---:|---:|---:|---|
| B | B1 | alternative_used | 70 | 70 | 70 / 255 (27.5%) | ok |
| B | B2 | alternative_used | 3 | 3 | 3 / 255 (1.2%) | insufficient |
| B | B3 | alternative_used | 51 | 51 | 51 / 255 (20.0%) | ok |
| B | B4 | alternative_used | 12 | 12 | 12 / 255 (4.7%) | insufficient |
| B | B6 | post_service_expectation, reason_rebooked_or_not, unmet_need | 134 | 119 | 119 / 255 (46.7%) | ok |
| C | C1 | unmet_need | 85 | 84 | 84 / 442 (19.0%) | ok |
| C | C2 | unmet_need | 39 | 39 | 39 / 442 (8.8%) | ok |
| C | C3 | reason_rebooked_or_not, unmet_need | 39 | 39 | 39 / 442 (8.8%) | ok |
| C | C4 | unmet_need | 40 | 40 | 40 / 442 (9.0%) | ok |
| C | C5 | unmet_need | 53 | 52 | 52 / 442 (11.8%) | ok |
| C | C6 | reason_rebooked_or_not | 26 | 23 | 23 / 442 (5.2%) | thin |
| D | D1 | reason_rebooked_or_not | 27 | 27 | 27 / 379 (7.1%) | thin |
| D | D2 | post_service_expectation, reason_rebooked_or_not | 76 | 71 | 71 / 379 (18.7%) | ok |
| D | D3 | post_service_expectation, reason_rebooked_or_not | 71 | 66 | 66 / 379 (17.4%) | ok |
| D | D4 | post_service_expectation, reason_rebooked_or_not, unmet_need | 52 | 52 | 52 / 379 (13.7%) | ok |

## Node details

### B — denominator `alternative_used`

- Field-present items: 136
- Reviewed leaf items: 255
- Leaf-only items added: 119
- Field-only items not in a leaf: 0
- Node denominator: 255 (alternative_used present plus reviewed B leaf items)
- Covered: 255 / 255 (100.0%)
- Unmapped: 0 / 255 (0.0%) [none 0 (0.0%); no leaf 0 (0.0%)]
- Positive non-loss items: 0 (0.0%)

#### B1 — Local provider

- Source field(s): alternative_used
- n unique: 70
- n exclusive: 70
- Share of node denominator: 70 / 255 (27.5%)
- Status: ok
- Source types: app_store 11 (15.7%), play_store 18 (25.7%), reddit 30 (42.9%), youtube 11 (15.7%)
- Star bands: 1-2 24 (34.3%), 4-5 5 (7.1%), not_rated 41 (58.6%)
- Examples:
  1. `03f7808712b7c7c0` — `local_provider` — "book urbanclap at home"
  2. `077b3997c6ca29ac` — `local_provider` — "Try any other service provider other than Urban Company"
  3. `0ecddc87944c53f4` — `local_provider` — "best service started by urban clap"

#### B2 — Neighbour, family or WhatsApp group

- Source field(s): alternative_used
- n unique: 3
- n exclusive: 3
- Share of node denominator: 3 / 255 (1.2%)
- Status: insufficient
- Source types: reddit 3 (100.0%)
- Star bands: not_rated 3 (100.0%)
- Examples:
  1. `46be440e84bf35c3` — `neighbour_family` — "Dont trust Urbanclap technicians blindly."
  2. `49972e24cc5dea54` — `whatsapp_group` — "I’ve tried justdial, urbanclap too, all are decent enough"
  3. `a6cae2f2f1eb313c` — `neighbour_family` — "We eventually found a carpenter through a relative."

#### B3 — Other app

- Source field(s): alternative_used
- n unique: 51
- n exclusive: 51
- Share of node denominator: 51 / 255 (20.0%)
- Status: ok
- Source types: app_store 17 (33.3%), play_store 11 (21.6%), reddit 19 (37.3%), youtube 4 (7.8%)
- Star bands: 1-2 21 (41.2%), 3 3 (5.9%), 4-5 4 (7.8%), not_rated 23 (45.1%)
- Examples:
  1. `03ca753cb19924db` — `other_app` — "i will never give a fake review or some dishonest review for anyone"
  2. `07b47f8fcc3ac6cb` — `other_app` — "No point in booking these expensive slots. I use native lock pro."
  3. `19b15a922b0d2450` — `other_app` — "I would not recommend Urban Company based on my experience."

#### B4 — DIY

- Source field(s): alternative_used
- n unique: 12
- n exclusive: 12
- Share of node denominator: 12 / 255 (4.7%)
- Status: insufficient
- Source types: reddit 6 (50.0%), youtube 6 (50.0%)
- Star bands: not_rated 12 (100.0%)
- Examples:
  1. `0ca0ee8e5a6cbfa3` — `diy` — "Book urbanclap or go to a parlour"
  2. `151efc89a9ebc809` — `diy` — "khud he saf kar leta hu"
  3. `15aad600073d0aca` — `diy` — "Should I get a sofa cleaning service (or something similar) from urbanclap for this?"

#### B6 — Customer support

- Source field(s): post_service_expectation, reason_rebooked_or_not, unmet_need
- n unique: 134
- n exclusive: 119
- Share of node denominator: 119 / 255 (46.7%)
- Status: ok
- Source types: app_store 46 (34.3%), play_store 58 (43.3%), reddit 11 (8.2%), youtube 19 (14.2%)
- Star bands: 1-2 83 (61.9%), 3 12 (9.0%), 4-5 9 (6.7%), not_rated 30 (22.4%)
- Examples:
  1. `03ca753cb19924db` — `urban company seems unfair to them` — "i will never give a fake review or some dishonest review for anyone"
  2. `093f54ead846547f` — `filter replacement response` — "This was a waste of money for me."
  3. `09815e6097997343` — `horrible experience with customer support and professionals` — "I wish I could give lower ratings than this for my experience, just horrible."

### C — denominator `unmet_need`

- Field-present items: 419
- Reviewed leaf items: 277
- Leaf-only items added: 23
- Field-only items not in a leaf: 165
- Node denominator: 442 (unmet_need present plus reviewed C leaf items)
- Covered: 277 / 442 (62.7%)
- Unmapped: 165 / 442 (37.3%) [none 38 (8.6%); no leaf 127 (28.7%)]
- Positive non-loss items: 0 (0.0%)

#### C1 — Coverage / provider availability

- Source field(s): unmet_need
- n unique: 85
- n exclusive: 84
- Share of node denominator: 84 / 442 (19.0%)
- Status: ok
- Source types: app_store 20 (23.5%), play_store 25 (29.4%), reddit 15 (17.6%), youtube 25 (29.4%)
- Star bands: 1-2 32 (37.6%), 3 3 (3.5%), 4-5 10 (11.8%), not_rated 40 (47.1%)
- Examples:
  1. `011a0214db8051d7` — `expand your services to Khammam, Telangana` — "expand your services to Khammam, Telangana"
  2. `01a0d0487daf9cd1` — `availability in Haryana mewat` — "Haryana mewat mein avilable hai"
  3. `0919b2a513f8d981` — `wet service for Daikin` — "Daikin me wet service nhi dete h guys"

#### C2 — Unavailable time slots

- Source field(s): unmet_need
- n unique: 39
- n exclusive: 39
- Share of node denominator: 39 / 442 (8.8%)
- Status: ok
- Source types: app_store 13 (33.3%), play_store 24 (61.5%), youtube 2 (5.1%)
- Star bands: 1-2 28 (71.8%), 3 5 (12.8%), 4-5 4 (10.3%), not_rated 2 (5.1%)
- Examples:
  1. `073edafe538c5179` — `next booking can only be made the next evening` — "professional after coming outside the building cancelled the service"
  2. `10d890f0c3df83b2` — `instant booking not available` — "some time instant booking not available"
  3. `15a8af2d7c8805ab` — `time slots not available for 2 days` — "every time when I'm checking time slots not available for 2 days"

#### C3 — Missing service options

- Source field(s): reason_rebooked_or_not, unmet_need
- n unique: 39
- n exclusive: 39
- Share of node denominator: 39 / 442 (8.8%)
- Status: ok
- Source types: app_store 10 (25.6%), play_store 11 (28.2%), reddit 10 (25.6%), youtube 8 (20.5%)
- Star bands: 1-2 12 (30.8%), 3 1 (2.6%), 4-5 8 (20.5%), not_rated 18 (46.2%)
- Examples:
  1. `0e34e88ccf1b9014` — `remove and clean it` — "They should remove and clean it."
  2. `0ff80f84da1426c2` — `conduct a proper technical inspection of the RO membrane and mineralisation cartridge` — "if the filtered water TDS has dropped from 20–30 ppm at installation to just 7 ppm, how can I be sure that the mineralisation"
  3. `14d0131e412746c5` — `easy wifi connection process for water purifier` — "urban company ka water purifier lena meri sabse badi galti thi"

#### C4 — Scope, workmanship or materials

- Source field(s): unmet_need
- n unique: 40
- n exclusive: 40
- Share of node denominator: 40 / 442 (9.0%)
- Status: ok
- Source types: app_store 1 (2.5%), play_store 5 (12.5%), reddit 2 (5.0%), youtube 32 (80.0%)
- Star bands: 1-2 5 (12.5%), 4-5 1 (2.5%), not_rated 34 (85.0%)
- Examples:
  1. `0546c0ef6017a970` — `koi saman nhi laate khud hi dena pdta hai` — "koi saman nhi laate khud hi dena pdta hai"
  2. `093d665d6bd79d4f` — `khana banane ka ya Safai ka` — "khana banane ka ya Safai ka mujhe Bata Dena urban company mein"
  3. `0c53782f6b4256d9` — `PCB nahin diya hai` — "PCB nahin diya hai bhai obdr me"

#### C5 — Pricing transparency

- Source field(s): unmet_need
- n unique: 53
- n exclusive: 52
- Share of node denominator: 52 / 442 (11.8%)
- Status: ok
- Source types: app_store 17 (32.1%), play_store 23 (43.4%), reddit 2 (3.8%), youtube 11 (20.8%)
- Star bands: 1-2 19 (35.8%), 3 5 (9.4%), 4-5 16 (30.2%), not_rated 13 (24.5%)
- Examples:
  1. `054f892b1aa47fc2` — `charging extra money after visit` — "while booking showing something and after visit charge extra money"
  2. `080190eac3f419ba` — `charges mentioned are totally misleading` — "charges mentioned are totally misleading."
  3. `117088be025a91d8` — `hidden cost` — "Beware! There are hidden cost."

#### C6 — Excessive charges

- Source field(s): reason_rebooked_or_not
- n unique: 26
- n exclusive: 23
- Share of node denominator: 23 / 442 (5.2%)
- Status: thin
- Source types: app_store 10 (38.5%), play_store 14 (53.8%), reddit 2 (7.7%)
- Star bands: 1-2 20 (76.9%), 3 3 (11.5%), 4-5 1 (3.8%), not_rated 2 (7.7%)
- Examples:
  1. `0f8aa7f00705ecc0` — `dynamic platform charges is an unnecessary additional charge` — "dynamic platform charges is an unnecessary additional charge and thus I'll reconsider using the app henceforth.."
  2. `109d10651f213f22` — `price their services so high you never wanna call them again` — "price their services so high you never wanna call them again."
  3. `1f1b2900b48dfb91` — `very worst service nowadays starting they offer in a less price then they wil charge so much` — "uninstalled use other better apps tgis is not good"

### D — denominator `reason_rebooked_or_not`

- Field-present items: 303
- Reviewed leaf items: 216
- Leaf-only items added: 76
- Field-only items not in a leaf: 163
- Node denominator: 379 (reason_rebooked_or_not present plus reviewed D leaf items)
- Covered: 216 / 379 (57.0%)
- Unmapped: 143 / 379 (37.7%) [none 79 (20.8%); no leaf 64 (16.9%)]
- Positive non-loss items: 20 (5.3%)

#### D1 — Professional cancellation

- Source field(s): reason_rebooked_or_not
- n unique: 27
- n exclusive: 27
- Share of node denominator: 27 / 379 (7.1%)
- Status: thin
- Source types: app_store 11 (40.7%), play_store 15 (55.6%), youtube 1 (3.7%)
- Star bands: 1-2 26 (96.3%), not_rated 1 (3.7%)
- Examples:
  1. `073edafe538c5179` — `professional after coming outside the building cancelled the service` — "professional after coming outside the building cancelled the service"
  2. `0ac4a8494ecff05f` — `No one showed up and UC team shined here by just saying it's cancelled` — "No one showed up. And there was no replacement"
  3. `0d3d3162100260d8` — `cancelled the service within just 5 minutes` — "cancelled the service within just 5 minutes."

#### D2 — Non-arrival, delays or poor communication

- Source field(s): post_service_expectation, reason_rebooked_or_not
- n unique: 76
- n exclusive: 71
- Share of node denominator: 71 / 379 (18.7%)
- Status: ok
- Source types: app_store 36 (47.4%), play_store 29 (38.2%), reddit 7 (9.2%), youtube 4 (5.3%)
- Star bands: 1-2 47 (61.8%), 3 7 (9.2%), 4-5 11 (14.5%), not_rated 11 (14.5%)
- Examples:
  1. `0f26b1a3cf00a9c6` — `expected for 2 hrs` — "he cleaned both bathroom in 1 hr"
  2. `11c2de2b86ade812` — `proper resolution` — "Extremely unprofessional service and poor customer support."
  3. `135e721ccc7e8f22` — `There is no instant maid available` — "It is a waste of time and money."

#### D3 — Work quality, failed repair or damage

- Source field(s): post_service_expectation, reason_rebooked_or_not
- n unique: 71
- n exclusive: 66
- Share of node denominator: 66 / 379 (17.4%)
- Status: ok
- Source types: app_store 16 (22.5%), play_store 23 (32.4%), reddit 6 (8.5%), youtube 26 (36.6%)
- Star bands: 1-2 35 (49.3%), 3 1 (1.4%), 4-5 3 (4.2%), not_rated 32 (45.1%)
- Examples:
  1. `00455c7c46c9f4b8` — `They don't resolve issue's properly` — "MADE A BIG MISTAKE BUYING THEIR RO."
  2. `093f54ead846547f` — `filter replacement` — "This was a waste of money for me."
  3. `0d2342e065533829` — `problems all over again after warranty` — "Would not recommend"

#### D4 — Refund or financial dispute

- Source field(s): post_service_expectation, reason_rebooked_or_not, unmet_need
- n unique: 52
- n exclusive: 52
- Share of node denominator: 52 / 379 (13.7%)
- Status: ok
- Source types: app_store 21 (40.4%), play_store 23 (44.2%), reddit 1 (1.9%), youtube 7 (13.5%)
- Star bands: 1-2 35 (67.3%), 3 4 (7.7%), 4-5 5 (9.6%), not_rated 8 (15.4%)
- Examples:
  1. `04133f637bbddf01` — `didn't get refund` — "Had a very bad experience with UC."
  2. `077b3997c6ca29ac` — `these guys are really rude and arrogant` — "Try any other service provider other than Urban Company"
  3. `0ce1293e315f5f7f` — `automatically refunding the money` — "The app first books and then cancels the booking without automatically refunding the money"

## Non-loss themes

### Positive

- Unique items: 20
- Source fields: reason_rebooked_or_not
- Source types: app_store 11 (55.0%), play_store 6 (30.0%), reddit 3 (15.0%)
- Star bands: 4-5 17 (85.0%), not_rated 3 (15.0%)
- Themes:
  - `reason_rebooked_or_not:11` — Excellent and professional service quality

### Context

- Unique items: 359
- Source fields: need_trigger
- Source types: app_store 57 (15.9%), play_store 76 (21.2%), reddit 79 (22.0%), youtube 147 (40.9%)
- Star bands: 1-2 107 (29.8%), 3 6 (1.7%), 4-5 20 (5.6%), not_rated 226 (63.0%)
- Themes:
  - `need_trigger:1` — Looking for a full-time maid
  - `need_trigger:2` — Pest control and odor concerns
  - `need_trigger:3` — Home repair and maintenance needs
  - `need_trigger:4` — Need home and kitchen cleaning
  - `need_trigger:5` — Water purifier issues and servicing
  - `need_trigger:6` — Sudden appliance breakdown or failure
  - `need_trigger:7` — Booking for festivals and events
  - `need_trigger:9` — Dealing with severe bedbug infestations
  - `need_trigger:10` — Need for beauty and painting services
  - `need_trigger:11` — Fixing leaking pipes and drainage
  - `need_trigger:12` — Specific Home Repairs and Treatments
  - `need_trigger:13` — Need AC Service And Repair
  - `need_trigger:14` — Moving home and missing help

## Warnings

- None
