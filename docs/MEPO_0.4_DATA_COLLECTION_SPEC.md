# MEPO 0.4.0 — Real-Data Collection Specification

**Purpose:** Give the business team a practical, privacy-conscious structure for collecting source data that can calibrate MEPO's demand, rental-duration, asset-economics, supplier-capacity and logistics models.

**Important:** MEPO is an analytical research kernel. These files are model inputs, not a production database or booking application. Do not create data that the business did not observe. Unknown values stay blank or are represented as unknown according to the schema; they must never be replaced with invented zeroes.

## 1. Minimum useful collection package

Start with these seven tables. They support the first real-data estimation and economic-calibration cycle:

| Priority | Template | One row means | Why MEPO needs it |
|---|---|---|---|
| P0 | `demand_requests_template.csv` | One distinct customer rental-intent/request | Counts total demand, converted demand and demand lost through stockouts, price or delivery time |
| P0 | `rental_episodes_template.csv` | One rental that was physically delivered | Estimates actual rental duration and handles currently active rentals as right-censored observations |
| P0 | `asset_registry_template.csv` | One physical equipment unit | Separates owned and third-party assets and supports lifecycle economics |
| P0 | `financial_transactions_template.csv` | One cash movement, settlement allocation or accounting entry | Preserves transaction semantics and supports later financial reconciliation without double-counting |
| P0 | `cost_events_template.csv` | One cost event or explicitly identified estimate | Builds per-rental, per-asset and fixed cost estimates |
| P0 | `supplier_contracts_template.csv` | One supplier/category contract version | Captures commission and responsibility rules over their effective dates |
| P0 | `segment_month_coverage_template.csv` | One category/location/month coverage record | Distinguishes a true zero-demand month from a period with missing source data |

Then collect the following if records exist:

| Priority | Template | Why it matters |
|---|---|---|
| P1 | `listing_availability_daily_template.csv` | Historical listing supply, stockouts, and 3P capacity by date |
| P1 | `rental_extensions_template.csv` | Extension frequency and changes to expected return dates |
| P1 | `asset_service_events_template.csv` | Maintenance/repair downtime and reliability |
| P1 | `supplier_offer_events_template.csv` | Actual owner responses, timeouts, partial acceptance and post-acceptance fulfillment reliability; defined in MEPO 0.6 |
| P1 | `logistics_legs_template.csv` | Actual delivery and collection time, distance and cost |
| P1 | `purchase_quotes_template.csv` | Real acquisition/setup quotes and procurement lead times |
| P2 | `listing_exposures_template.csv` | Customer choice sets and observational price/listing preference associations (not causal elasticity) |
| P2 | `location_zones_template.csv` | Geographic aggregation without exposing customer addresses |
| P2 | `travel_time_matrix_template.csv` | Road-network rather than straight-line routing impedance |
| P2 | `logistics_capacity_template.csv` | Owned/contracted vehicle and driver capacity/costs |

P0 is enough to start descriptive demand and rental-duration estimation and to validate/assemble financial and cost inputs for a later reconciliation model. The current MEPO 0.4 baseline validates and hashes financial/cost rows; it does not calculate a fully reconciled profit statement. P0 is not enough for reliable customer-choice, supplier-response or road-routing estimation. MEPO 0.5 requires actual listing exposure/decision rows; MEPO 0.6 requires the separate supplier-offer event table. The owner-response estimator only applies to offers actually sent and does not infer participation by uncontacted owners.

## 2. Table-by-table instructions

### 2.1 `demand_requests_template.csv` — critical

One row per **distinct customer intent**, not one row per phone call/message and not only completed rentals. Include requests that could not be served because no equipment was available. A follow-up about the same underlying need should retain the same `request_id`; a genuinely new rental need gets a new ID.

- `request_id`: unique pseudonymous request key.
- `customer_anon_id`: optional stable pseudonymous customer key. Never put name, phone or national ID here.
- `request_received_at`: timestamp when the rental intent first reached the business, ISO-8601 with offset.
- `equipment_category`, `location_id`: the requested category and anonymized service zone.
- `requested_start_at`, `requested_duration_days`: what the customer requested, not what ultimately happened.
- `outcome`: one of the exact schema values: `converted_to_rental`, `lost_no_availability`, `lost_price`, `lost_delivery_time`, `customer_withdrew`, `cancelled_before_delivery`, `other_or_unknown`.
- `selected_listing_id`, `selected_channel`: populate only when a specific listing was selected/quoted; both fields must be present together.
- `quoted_rental_amount_toman`: full quoted rental amount for the requested period, not daily price.
- `quoted_delivery_fee_toman`: quoted delivery/collection fee. Use zero only if it was explicitly free.
- `source_channel`: phone, website, messenger, referral, walk-in or other.
- `lost_reason_note`: concise non-sensitive explanation where useful.

**Do not restrict this file to paid bookings.** Doing so would remove lost demand and systematically understate demand during stockouts.

### 2.2 `rental_episodes_template.csv` — critical

One row per rental that reached physical delivery to the customer.

- `delivered_at` is the actual handover timestamp; it is the start of observed physical rental duration.
- `actual_return_at` is the actual physical collection/return time when `termination_status=returned`.
- For a rental still with the customer at extraction time, set `termination_status=ongoing`, leave `actual_return_at` and `competing_event_at` blank, and set `observed_through_at` to the extraction/censoring timestamp. This is an administrative right-censor, not a missing return to be imputed.
- For an asset that was lost, written off, or ended for another non-return reason, set the matching `termination_status` and `competing_event_at`. Do not encode a loss as an ordinary ongoing/censored rental. The current Kaplan-Meier return estimator retains but excludes these competing events; a later competing-risks model will analyze them.
- `planned_return_at` is the agreed return date at the time of original rental. Extension history belongs in `rental_extensions_template.csv`.
- Do not create an episode for a booking cancelled before physical delivery.

Never estimate actual duration from the original planned duration when the actual return is available.

### 2.3 `asset_registry_template.csv` — critical

One row per physical device. Keep `asset_id` stable through all rentals and service events. Do not merge models with materially different capabilities, dimensions or operating constraints into one category/segment.

`channel` is `owned_listing` or `third_party_listing`. `purchase_cost_toman`, `useful_life_months` and `residual_value_toman` are optional when unknown; do not fabricate them. `vehicle_load_units` is a normalized logistics-capacity measure, not kilograms; only populate it when the operations team has a consistent loading rule.

### 2.4 `financial_transactions_template.csv` — critical

One row per actual or explicitly estimated cash/settlement event. Include customer receipts, independent-owner payouts, platform commission, delivery collections, delivery-provider payments, deposits received/refunded, refunds, payment-processor costs, taxes and chargebacks.

- `transaction_role` is required and distinguishes `cash_movement`, `settlement_allocation`, `revenue_recognition`, `cost_recognition` and `adjustment`. It describes what the source row represents; it does not by itself decide external principal/agent revenue recognition.
- `amount_toman` is non-negative; `direction` is the direction from the platform perspective. For non-cash allocation/recognition rows, it is the accounting/settlement sign, not proof of a bank movement.
- `status` distinguishes settled, pending, failed and reversed.
- `record_basis` identifies bank statement, payment processor, accounting record, cash receipt or estimate.
- `external_reference` should be an internal invoice/statement reference, not a customer's personal information.

Deposits must remain identifiable as deposits; they are not rental revenue. Do not net owner payouts or delivery-provider payments into an unexplained single figure. A gross customer receipt is a cash movement; a commission retained from the supplier settlement may be a settlement allocation rather than a second cash inflow. `financial_transactions.csv` is the cash/settlement/recognition ledger; `cost_events.csv` is the analytical cost-event view. When both refer to the same payment, link them and count the economic cost only once in downstream models.

### 2.5 `cost_events_template.csv` — critical

One row per cost item. Link it to a rental, asset, listing, segment or location wherever possible. Capture delivery and collection separately where the accounting source separates them. Distinguish actual invoices/cash/accounting entries from estimates using `record_basis`. If the same cost is also represented in `financial_transactions.csv`, populate `financial_transaction_id` so the two views can be reconciled; do not sum the same underlying cost twice.

If a cost is genuinely zero, enter `0`. If it is unknown or not recorded, leave it blank only where the schema permits; otherwise do not invent a row. A separate coverage note must say that the cost source is unavailable.

### 2.6 `supplier_contracts_template.csv` — critical

One row per owner × equipment category × effective contract period. If commission or cost responsibility changes, add a new row with a new effective period; do not overwrite historical terms.

Record the commission as a fraction (`0.15` = 15%), not `15`. Responsibilities for maintenance, cleaning and delivery must match the signed/current agreement.

### 2.7 `segment_month_coverage_template.csv` — critical for incomplete exports

One row per equipment-category/location/month. Include a row for **every calendar month in the declared observation window for every category/location segment being analysed**, even when there were zero requests in that month. `calendar_days` is always the true number of days in that calendar month. `observed_days` is the number of days within the intersection of (a) MEPO's declared observation window and (b) that calendar month for which the source reliably captured all incoming customer intents. For example, if the declared observation window covers January 10–20 inclusive, the maximum `observed_days` is 11 even though `calendar_days` is 31. If the source was also unavailable during part of that overlap, reduce `observed_days` and describe the missing dates in `missing_period_note`. If the only reason `observed_days < calendar_days` is that the declared observation window covers only part of the month, note `outside_declared_observation_window` so the partial-month record is explicit. A month with zero observed days is not a zero-demand month; it must not be interpreted as zero demand.

### 2.8 `listing_availability_daily_template.csv` — high value

One row per listing per date, representing the supply status known on that date. `available_units=0` means the listing was known to have no available units. If historical availability is unknown, do not manufacture daily zero/one values; omit the unavailable period and record the coverage gap in metadata.

This table is essential for interpreting stockouts and supplier capacity. Today's availability must not be used as if it were historical availability.

### 2.9 `rental_extensions_template.csv` — high value

One row per extension request, including accepted, rejected, withdrawn and pending requests. Accepted extensions require the new agreed return timestamp and incremental rental amount. Do not overwrite the original planned return date in the rental episode.

### 2.10 `asset_service_events_template.csv` — high value

One row per cleaning, inspection, calibration, preventive maintenance or repair event that affects equipment availability. For completed events, include when the asset became available again. Link to a cost event when the amount is separately recorded.

### 2.11 `logistics_legs_template.csv` — high value

One row per physical leg. Delivery and collection are separate observations. Use actual timestamps and actual distance/paid time if recorded. A planned route is not an actual trip. Do not calculate road distance from straight-line distance and label it actual.

### 2.12 `purchase_quotes_template.csv` — high value

One row per vendor quote/model/location/date. Capture equipment price, setup, delivery/installation, lead time, warranty, quote validity and expected life/residual only when the vendor or asset team supplied them.

### 2.13 `listing_exposures_template.csv` — for MEPO 0.5 listing-choice estimation

One row per alternative listing actually shown in a single customer decision set. All alternatives in the same `choice_set_id` belong to one comparison opportunity. Mark the selected listing with `chosen=true`; if the customer selected none, all alternatives are `chosen=false`.

**0.5 schema addition:** provide `request_id` when the display event can be linked to the P0 demand request, and repeat one `decision_resolution` value across every row in the set: `selected`, `no_purchase`, `pending`, or `unknown`. A `selected` set must have exactly one `chosen=true` row. A `no_purchase` set has no chosen row and may be used as an observed outside-option outcome only after the decision is genuinely resolved. `pending` and `unknown` sets must have no chosen row and are excluded from estimation; do not code missing follow-up as `no_purchase`.

`quoted_total_toman` is rental + delivery + platform service fee, excluding the separately recorded refundable deposit. The deposit may still affect customer choice and must not be added to rental revenue. All rows in one `choice_set_id` must describe the same request/customer intent, decision resolution and exposure moment; displayed ranks must be unique.

This table must come from recorded exposure/quote history. Do not reconstruct alternatives from listings that happened to exist but were not shown to the customer. Without exposure data, MEPO cannot defensibly estimate listing-choice associations, let alone causal price response, from completed rentals alone.

### 2.14–2.16 Location, road impedance and logistics capacity

Use anonymized planning zones, not customer street addresses. A `travel_time_matrix` should use road-network/GPS-observed travel times and distances, separated by time period when the source supports it. A vehicle capacity unit must use the same normalized load convention as routing tasks; do not mix kilograms, device counts and arbitrary units.

## 3. Time, money and identifiers

- Timezone: use the actual local timezone with an explicit ISO-8601 offset on every timestamp (e.g. `2026-12-19T14:30:00+03:30`). Never mix naive timestamps and UTC/local timestamps.
- Currency: current MEPO financial models use Toman. If source records are in Rial or another currency, convert only through a separately documented transformation and preserve original amount/currency outside the model-ready export.
- Date windows: metadata uses `observation_start` inclusive and `observation_end_exclusive` exclusive.
- Identifiers: stable pseudonymous IDs such as `REQ-...`, `RNT-...`, `AST-...`, `LST-...`, `OWN-...`, `CS-...`.
- Deduplication: one distinct rental intent per `request_id`; one physical rental episode per `rental_id`; one physical unit per `asset_id`.
- Unknown is not zero. Blank is not zero. Zero means the source confirms zero.

## 4. Privacy and data minimization

Do **not** export:

- customer/patient full names, phone numbers, national IDs or exact home addresses;
- diagnoses, treatment details, medical records or other clinical information;
- owner personal identifiers or bank-account credentials.

Use pseudonymous identifiers and anonymized neighbourhood/zone locations. If a separate secure internal system needs exact addresses for actual service delivery, keep them outside the MEPO research dataset. MEPO's analytical routing can use zone centroids or an approved de-identified travel matrix.

## 5. Coverage and minimum history

- Prefer 12–24 months of history to inspect annual seasonality and changing market conditions.
- Six months can support an initial descriptive baseline, but not a confident annual seasonal model.
- For demand, include all known requests and inquiries, not just completed transactions.
- For duration, include ongoing rentals with a valid `observed_through_at` censoring timestamp.
- For supplier capacity, report exactly which dates are historically observed and which are unavailable.
- For costs, provide both the raw source references and the allocation rule if a shared cost is allocated to categories or rentals.

If the business has only partial history, submit it with explicit coverage metadata. MEPO will report the limits; the team must not fill gaps by guessing.

## 6. Submission protocol for the team

1. Copy the blank templates from `data/templates/estimation/`.
2. Export source records without modifying the original export.
3. Prepare a de-identified model-ready copy.
4. Populate `observation_metadata_template.json` for each export batch.
5. Keep the original raw extract immutable in the secure business repository; only approved de-identified data should enter MEPO.
6. Run validation before analysis:

```bash
python -m examples.estimation.validate_real_data \
  --data-dir /path/to/estimation-csvs \
  --metadata /path/to/observation_metadata.json
```

7. Fix row-level validation errors at source; do not bypass validators.
8. Record missing tables/periods in the metadata and handoff note.

## 7. What the first real-data run will estimate

With P0 tables, MEPO 0.4 can produce:

- monthly request rate by equipment category and service zone;
- conversion and explicitly observed no-availability loss shares;
- exact Poisson confidence intervals for request rates;
- Kaplan-Meier rental-duration curves and restricted mean duration, including active rentals as right-censored observations;
- validated and provenance-hashed financial transaction and cost-event inputs for a later reconciled contribution/cash-flow model (the current 0.4 runner does not yet calculate a complete profit statement).

With P1/P2 tables, later versions can add:

- availability-conditioned demand and stockout analysis;
- supplier-capacity reliability and service downtime;
- customer choice and price-response estimation;
- road-network logistics cost/time calibration;
- procurement and asset lifecycle calibration.

The first report must distinguish observed counts, estimates, assumptions and missingness. No synthetic demonstration value may be copied into a real business decision memo. The current 0.4 batch estimator validates and hashes financial/cost rows but does not yet compute a fully reconciled profit statement; that belongs to a later financial module.
