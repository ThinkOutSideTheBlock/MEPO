# MEPO 0.4.0 Synthetic Estimation Demo

- Demand requests: 482
- Rental episodes: 312
- Segment-month coverage rows: 24
- Provenance: SYNTHETIC ONLY

## Monthly demand rates (requests per 30 days)

| Category | Location | Month | Requests | Converted | No-availability lost | Rate / 30d | 95% CI |
|---|---|---:|---:|---:|---:|---:|---:|
| bilirubin_device | central | 2026-01 | 29 | 18 | 5 | 28.06 | [18.80, 40.31] |
| bilirubin_device | central | 2026-02 | 32 | 16 | 5 | 34.29 | [23.45, 48.40] |
| bilirubin_device | central | 2026-03 | 42 | 31 | 4 | 40.65 | [29.29, 54.94] |
| bilirubin_device | central | 2026-04 | 32 | 22 | 6 | 32.00 | [21.89, 45.17] |
| bilirubin_device | central | 2026-05 | 24 | 15 | 4 | 23.23 | [14.88, 34.56] |
| bilirubin_device | central | 2026-06 | 25 | 16 | 5 | 25.00 | [16.18, 36.90] |
| bilirubin_device | west | 2026-01 | 13 | 8 | 1 | 12.58 | [6.70, 21.51] |
| bilirubin_device | west | 2026-02 | 12 | 9 | 1 | 12.86 | [6.64, 22.46] |
| bilirubin_device | west | 2026-03 | 19 | 13 | 2 | 18.39 | [11.07, 28.71] |
| bilirubin_device | west | 2026-04 | 21 | 15 | 2 | 21.00 | [13.00, 32.10] |
| bilirubin_device | west | 2026-05 | 21 | 15 | 1 | 20.32 | [12.58, 31.07] |
| bilirubin_device | west | 2026-06 | 17 | 11 | 2 | 17.00 | [9.90, 27.22] |
| hospital_bed | central | 2026-01 | 20 | 11 | 5 | 19.35 | [11.82, 29.89] |
| hospital_bed | central | 2026-02 | 17 | 12 | 0 | 18.21 | [10.61, 29.16] |
| hospital_bed | central | 2026-03 | 23 | 13 | 2 | 22.26 | [14.11, 33.40] |
| hospital_bed | central | 2026-04 | 23 | 12 | 5 | 23.00 | [14.58, 34.51] |
| hospital_bed | central | 2026-05 | 20 | 15 | 2 | 19.35 | [11.82, 29.89] |
| hospital_bed | central | 2026-06 | 28 | 20 | 2 | 28.00 | [18.61, 40.47] |
| hospital_bed | west | 2026-01 | 12 | 7 | 1 | 11.61 | [6.00, 20.29] |
| hospital_bed | west | 2026-02 | 9 | 5 | 2 | 9.64 | [4.41, 18.31] |
| hospital_bed | west | 2026-03 | 13 | 9 | 2 | 12.58 | [6.70, 21.51] |
| hospital_bed | west | 2026-04 | 13 | 9 | 1 | 13.00 | [6.92, 22.23] |
| hospital_bed | west | 2026-05 | 9 | 6 | 2 | 8.71 | [3.98, 16.53] |
| hospital_bed | west | 2026-06 | 8 | 6 | 1 | 8.00 | [3.45, 15.76] |

## Rental-duration estimates

| Category | Location | Channel | n | Returned | Censored | Median days | RMST ≤10 days |
|---|---|---|---:|---:|---:|---:|---:|
| bilirubin_device | central | owned_listing | 45 | 45 | 0 | 4.00 | 4.62 |
| bilirubin_device | central | third_party_listing | 72 | 69 | 3 | 5.00 | 5.43 |
| bilirubin_device | west | owned_listing | 33 | 31 | 2 | 5.00 | 5.40 |
| bilirubin_device | west | third_party_listing | 38 | 36 | 2 | 5.00 | 5.93 |
| hospital_bed | central | owned_listing | 34 | 31 | 3 | 4.00 | 4.59 |
| hospital_bed | central | third_party_listing | 48 | 46 | 2 | 5.00 | 5.38 |
| hospital_bed | west | owned_listing | 16 | 15 | 1 | 5.00 | 5.33 |
| hospital_bed | west | third_party_listing | 26 | 25 | 1 | 5.00 | 5.68 |

## Interpretation limits

These are descriptive estimates from generated data. They validate aggregation and survival-estimation code only. They are not real demand forecasts, rental-duration assumptions, or business recommendations.
