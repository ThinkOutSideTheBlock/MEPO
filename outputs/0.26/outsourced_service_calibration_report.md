# MEPO 0.26 Outsourced-Service Calibration

- Dataset: `mepo-0.26-outsourced-service-synthetic-v1`
- Provenance: **SYNTHETIC**
- Cases: 185
- Accepted response cases: 124
- Rejected response cases: 27
- No response by cutoff: 34
- Released cases: 97
- Terminal cases: 18

## Stage estimates

| Stage | Group | Entered | Completed | Competing | Right-censored | CIF P50 hours | CIF P90 hours |
|---|---|---:|---:|---:|---:|---:|---:|
| response_delay | overall=all | 185 | 151 | 16 | 18 | 12.0 | not reached |
| response_delay | channel=owned_listing | 148 | 122 | 11 | 15 | 12.0 | not reached |
| response_delay | channel=third_party_listing | 37 | 29 | 5 | 3 | 12.0 | not reached |
| response_delay | contractor_id=all | 29 | 0 | 16 | 13 | not reached | not reached |
| response_delay | contractor_id=CONTRACTOR-01 | 38 | 37 | 0 | 1 | 11.0 | 19.0 |
| response_delay | contractor_id=CONTRACTOR-02 | 42 | 40 | 0 | 2 | 9.0 | 19.0 |
| response_delay | contractor_id=CONTRACTOR-03 | 36 | 35 | 0 | 1 | 12.0 | 17.0 |
| response_delay | contractor_id=CONTRACTOR-04 | 40 | 39 | 0 | 1 | 11.0 | 18.0 |
| response_delay | equipment_category=hospital_bed | 62 | 49 | 4 | 9 | 15.0 | not reached |
| response_delay | equipment_category=oxygen_concentrator | 62 | 54 | 4 | 4 | 11.0 | not reached |
| response_delay | equipment_category=wheelchair | 61 | 48 | 8 | 5 | 13.0 | not reached |
| response_delay | model_name=HOSPITAL_BED-MODEL-1 | 31 | 22 | 3 | 6 | 16.0 | not reached |
| response_delay | model_name=HOSPITAL_BED-MODEL-2 | 31 | 27 | 1 | 3 | 10.0 | not reached |
| response_delay | model_name=OXYGEN_CONCENTRATOR-MODEL-1 | 31 | 27 | 3 | 1 | 12.0 | not reached |
| response_delay | model_name=OXYGEN_CONCENTRATOR-MODEL-2 | 31 | 27 | 1 | 3 | 10.0 | not reached |
| response_delay | model_name=WHEELCHAIR-MODEL-1 | 31 | 23 | 4 | 4 | 12.0 | not reached |
| response_delay | model_name=WHEELCHAIR-MODEL-2 | 30 | 25 | 4 | 1 | 13.0 | not reached |
| response_delay | location_id=central | 63 | 52 | 3 | 8 | 11.0 | not reached |
| response_delay | location_id=east | 60 | 48 | 6 | 6 | 14.0 | not reached |
| response_delay | location_id=west | 62 | 51 | 7 | 4 | 11.0 | not reached |
| handover_delay | overall=all | 124 | 124 | 0 | 0 | 7.0 | 13.0 |
| handover_delay | channel=owned_listing | 101 | 101 | 0 | 0 | 7.0 | 13.0 |
| handover_delay | channel=third_party_listing | 23 | 23 | 0 | 0 | 7.0 | 13.0 |
| handover_delay | contractor_id=CONTRACTOR-01 | 29 | 29 | 0 | 0 | 7.0 | 13.0 |
| handover_delay | contractor_id=CONTRACTOR-02 | 36 | 36 | 0 | 0 | 6.0 | 14.0 |
| handover_delay | contractor_id=CONTRACTOR-03 | 28 | 28 | 0 | 0 | 6.0 | 13.0 |
| handover_delay | contractor_id=CONTRACTOR-04 | 31 | 31 | 0 | 0 | 9.0 | 14.0 |
| handover_delay | equipment_category=hospital_bed | 41 | 41 | 0 | 0 | 7.0 | 13.0 |
| handover_delay | equipment_category=oxygen_concentrator | 42 | 42 | 0 | 0 | 7.0 | 13.0 |
| handover_delay | equipment_category=wheelchair | 41 | 41 | 0 | 0 | 8.0 | 13.0 |
| handover_delay | model_name=HOSPITAL_BED-MODEL-1 | 17 | 17 | 0 | 0 | 8.0 | 13.0 |
| handover_delay | model_name=HOSPITAL_BED-MODEL-2 | 24 | 24 | 0 | 0 | 7.0 | 13.0 |
| handover_delay | model_name=OXYGEN_CONCENTRATOR-MODEL-1 | 20 | 20 | 0 | 0 | 6.0 | 12.0 |
| handover_delay | model_name=OXYGEN_CONCENTRATOR-MODEL-2 | 22 | 22 | 0 | 0 | 8.0 | 14.0 |
| handover_delay | model_name=WHEELCHAIR-MODEL-1 | 20 | 20 | 0 | 0 | 7.0 | 13.0 |
| handover_delay | model_name=WHEELCHAIR-MODEL-2 | 21 | 21 | 0 | 0 | 9.0 | 13.0 |
| handover_delay | location_id=central | 41 | 41 | 0 | 0 | 7.0 | 13.0 |
| handover_delay | location_id=east | 39 | 39 | 0 | 0 | 6.0 | 13.0 |
| handover_delay | location_id=west | 44 | 44 | 0 | 0 | 8.0 | 14.0 |
| outbound_transit | overall=all | 124 | 119 | 1 | 4 | 4.0 | 8.0 |
| outbound_transit | channel=owned_listing | 101 | 96 | 1 | 4 | 4.0 | 8.0 |
| outbound_transit | channel=third_party_listing | 23 | 23 | 0 | 0 | 4.0 | 8.0 |
| outbound_transit | contractor_id=CONTRACTOR-01 | 29 | 29 | 0 | 0 | 4.0 | 8.0 |
| outbound_transit | contractor_id=CONTRACTOR-02 | 36 | 33 | 0 | 3 | 4.0 | 8.0 |
| outbound_transit | contractor_id=CONTRACTOR-03 | 28 | 26 | 1 | 1 | 4.0 | 8.0 |
| outbound_transit | contractor_id=CONTRACTOR-04 | 31 | 31 | 0 | 0 | 5.0 | 8.0 |
| outbound_transit | equipment_category=hospital_bed | 41 | 40 | 0 | 1 | 4.0 | 8.0 |
| outbound_transit | equipment_category=oxygen_concentrator | 42 | 40 | 1 | 1 | 4.0 | 8.0 |
| outbound_transit | equipment_category=wheelchair | 41 | 39 | 0 | 2 | 4.0 | 8.0 |
| outbound_transit | model_name=HOSPITAL_BED-MODEL-1 | 17 | 17 | 0 | 0 | 4.0 | 8.0 |
| outbound_transit | model_name=HOSPITAL_BED-MODEL-2 | 24 | 23 | 0 | 1 | 4.0 | 8.0 |
| outbound_transit | model_name=OXYGEN_CONCENTRATOR-MODEL-1 | 20 | 19 | 1 | 0 | 3.0 | 7.0 |
| outbound_transit | model_name=OXYGEN_CONCENTRATOR-MODEL-2 | 22 | 21 | 0 | 1 | 4.0 | 8.0 |
| outbound_transit | model_name=WHEELCHAIR-MODEL-1 | 20 | 19 | 0 | 1 | 2.0 | 8.0 |
| outbound_transit | model_name=WHEELCHAIR-MODEL-2 | 21 | 20 | 0 | 1 | 4.0 | 7.0 |
| outbound_transit | location_id=central | 41 | 40 | 0 | 1 | 4.0 | 7.0 |
| outbound_transit | location_id=east | 39 | 37 | 1 | 1 | 4.0 | 8.0 |
| outbound_transit | location_id=west | 44 | 42 | 0 | 2 | 4.0 | 8.0 |
| contractor_queue | overall=all | 119 | 115 | 0 | 4 | 28.0 | 45.0 |
| contractor_queue | channel=owned_listing | 96 | 92 | 0 | 4 | 27.0 | 46.0 |
| contractor_queue | channel=third_party_listing | 23 | 23 | 0 | 0 | 31.0 | 42.0 |
| contractor_queue | contractor_id=CONTRACTOR-01 | 29 | 29 | 0 | 0 | 27.0 | 45.0 |
| contractor_queue | contractor_id=CONTRACTOR-02 | 33 | 31 | 0 | 2 | 31.0 | 47.0 |
| contractor_queue | contractor_id=CONTRACTOR-03 | 26 | 24 | 0 | 2 | 30.0 | 48.0 |
| contractor_queue | contractor_id=CONTRACTOR-04 | 31 | 31 | 0 | 0 | 23.0 | 38.0 |
| contractor_queue | equipment_category=hospital_bed | 40 | 38 | 0 | 2 | 23.0 | 46.0 |
| contractor_queue | equipment_category=oxygen_concentrator | 40 | 40 | 0 | 0 | 23.0 | 42.0 |
| contractor_queue | equipment_category=wheelchair | 39 | 37 | 0 | 2 | 29.0 | 46.0 |
| contractor_queue | model_name=HOSPITAL_BED-MODEL-1 | 17 | 15 | 0 | 2 | 18.0 | not reached |
| contractor_queue | model_name=HOSPITAL_BED-MODEL-2 | 23 | 23 | 0 | 0 | 24.0 | 46.0 |
| contractor_queue | model_name=OXYGEN_CONCENTRATOR-MODEL-1 | 19 | 19 | 0 | 0 | 29.0 | 45.0 |
| contractor_queue | model_name=OXYGEN_CONCENTRATOR-MODEL-2 | 21 | 21 | 0 | 0 | 23.0 | 41.0 |
| contractor_queue | model_name=WHEELCHAIR-MODEL-1 | 19 | 19 | 0 | 0 | 31.0 | 45.0 |
| contractor_queue | model_name=WHEELCHAIR-MODEL-2 | 20 | 18 | 0 | 2 | 28.0 | 47.0 |
| contractor_queue | location_id=central | 40 | 38 | 0 | 2 | 28.0 | 44.0 |
| contractor_queue | location_id=east | 37 | 36 | 0 | 1 | 20.0 | 46.0 |
| contractor_queue | location_id=west | 42 | 41 | 0 | 1 | 31.0 | 45.0 |
| repair_duration | overall=all | 115 | 111 | 0 | 4 | 61.0 | 111.0 |
| repair_duration | channel=owned_listing | 92 | 89 | 0 | 3 | 61.0 | 112.0 |
| repair_duration | channel=third_party_listing | 23 | 22 | 0 | 1 | 59.0 | 97.0 |
| repair_duration | contractor_id=CONTRACTOR-01 | 29 | 28 | 0 | 1 | 52.0 | 111.0 |
| repair_duration | contractor_id=CONTRACTOR-02 | 31 | 31 | 0 | 0 | 38.0 | 109.0 |
| repair_duration | contractor_id=CONTRACTOR-03 | 24 | 22 | 0 | 2 | 63.0 | 118.0 |
| repair_duration | contractor_id=CONTRACTOR-04 | 31 | 30 | 0 | 1 | 63.0 | 108.0 |
| repair_duration | equipment_category=hospital_bed | 38 | 36 | 0 | 2 | 57.0 | 115.0 |
| repair_duration | equipment_category=oxygen_concentrator | 40 | 39 | 0 | 1 | 58.0 | 109.0 |
| repair_duration | equipment_category=wheelchair | 37 | 36 | 0 | 1 | 67.0 | 112.0 |
| repair_duration | model_name=HOSPITAL_BED-MODEL-1 | 15 | 13 | 0 | 2 | 68.0 | not reached |
| repair_duration | model_name=HOSPITAL_BED-MODEL-2 | 23 | 23 | 0 | 0 | 57.0 | 106.0 |
| repair_duration | model_name=OXYGEN_CONCENTRATOR-MODEL-1 | 19 | 19 | 0 | 0 | 60.0 | 116.0 |
| repair_duration | model_name=OXYGEN_CONCENTRATOR-MODEL-2 | 21 | 20 | 0 | 1 | 58.0 | 109.0 |
| repair_duration | model_name=WHEELCHAIR-MODEL-1 | 19 | 18 | 0 | 1 | 61.0 | 112.0 |
| repair_duration | model_name=WHEELCHAIR-MODEL-2 | 18 | 18 | 0 | 0 | 72.0 | 112.0 |
| repair_duration | location_id=central | 38 | 37 | 0 | 1 | 58.0 | 111.0 |
| repair_duration | location_id=east | 36 | 35 | 0 | 1 | 67.0 | 109.0 |
| repair_duration | location_id=west | 41 | 39 | 0 | 2 | 57.0 | 112.0 |
| contractor_post_repair_delay | overall=all | 111 | 110 | 0 | 1 | 5.0 | 11.0 |
| contractor_post_repair_delay | channel=owned_listing | 89 | 88 | 0 | 1 | 5.0 | 12.0 |
| contractor_post_repair_delay | channel=third_party_listing | 22 | 22 | 0 | 0 | 6.0 | 11.0 |
| contractor_post_repair_delay | contractor_id=CONTRACTOR-01 | 28 | 28 | 0 | 0 | 6.0 | 12.0 |
| contractor_post_repair_delay | contractor_id=CONTRACTOR-02 | 31 | 30 | 0 | 1 | 3.0 | 11.0 |
| contractor_post_repair_delay | contractor_id=CONTRACTOR-03 | 22 | 22 | 0 | 0 | 7.0 | 10.0 |
| contractor_post_repair_delay | contractor_id=CONTRACTOR-04 | 30 | 30 | 0 | 0 | 6.0 | 11.0 |
| contractor_post_repair_delay | equipment_category=hospital_bed | 36 | 36 | 0 | 0 | 5.0 | 11.0 |
| contractor_post_repair_delay | equipment_category=oxygen_concentrator | 39 | 38 | 0 | 1 | 6.0 | 12.0 |
| contractor_post_repair_delay | equipment_category=wheelchair | 36 | 36 | 0 | 0 | 5.0 | 12.0 |
| contractor_post_repair_delay | model_name=HOSPITAL_BED-MODEL-1 | 13 | 13 | 0 | 0 | 7.0 | 12.0 |
| contractor_post_repair_delay | model_name=HOSPITAL_BED-MODEL-2 | 23 | 23 | 0 | 0 | 5.0 | 10.0 |
| contractor_post_repair_delay | model_name=OXYGEN_CONCENTRATOR-MODEL-1 | 19 | 19 | 0 | 0 | 7.0 | 11.0 |
| contractor_post_repair_delay | model_name=OXYGEN_CONCENTRATOR-MODEL-2 | 20 | 19 | 0 | 1 | 3.0 | 12.0 |
| contractor_post_repair_delay | model_name=WHEELCHAIR-MODEL-1 | 18 | 18 | 0 | 0 | 5.0 | 12.0 |
| contractor_post_repair_delay | model_name=WHEELCHAIR-MODEL-2 | 18 | 18 | 0 | 0 | 3.0 | 12.0 |
| contractor_post_repair_delay | location_id=central | 37 | 37 | 0 | 0 | 4.0 | 10.0 |
| contractor_post_repair_delay | location_id=east | 35 | 35 | 0 | 0 | 7.0 | 12.0 |
| contractor_post_repair_delay | location_id=west | 39 | 38 | 0 | 1 | 6.0 | 11.0 |
| return_transit | overall=all | 110 | 106 | 0 | 4 | 11.0 | 18.0 |
| return_transit | channel=owned_listing | 88 | 84 | 0 | 4 | 10.0 | 18.0 |
| return_transit | channel=third_party_listing | 22 | 22 | 0 | 0 | 13.0 | 18.0 |
| return_transit | contractor_id=CONTRACTOR-01 | 28 | 28 | 0 | 0 | 11.0 | 18.0 |
| return_transit | contractor_id=CONTRACTOR-02 | 30 | 29 | 0 | 1 | 9.0 | 17.0 |
| return_transit | contractor_id=CONTRACTOR-03 | 22 | 21 | 0 | 1 | 12.0 | 18.0 |
| return_transit | contractor_id=CONTRACTOR-04 | 30 | 28 | 0 | 2 | 10.0 | 17.0 |
| return_transit | equipment_category=hospital_bed | 36 | 35 | 0 | 1 | 11.0 | 17.0 |
| return_transit | equipment_category=oxygen_concentrator | 38 | 35 | 0 | 3 | 12.0 | 18.0 |
| return_transit | equipment_category=wheelchair | 36 | 36 | 0 | 0 | 9.0 | 18.0 |
| return_transit | model_name=HOSPITAL_BED-MODEL-1 | 13 | 13 | 0 | 0 | 13.0 | 16.0 |
| return_transit | model_name=HOSPITAL_BED-MODEL-2 | 23 | 22 | 0 | 1 | 10.0 | 17.0 |
| return_transit | model_name=OXYGEN_CONCENTRATOR-MODEL-1 | 19 | 18 | 0 | 1 | 14.0 | 18.0 |
| return_transit | model_name=OXYGEN_CONCENTRATOR-MODEL-2 | 19 | 17 | 0 | 2 | 7.0 | not reached |
| return_transit | model_name=WHEELCHAIR-MODEL-1 | 18 | 18 | 0 | 0 | 6.0 | 18.0 |
| return_transit | model_name=WHEELCHAIR-MODEL-2 | 18 | 18 | 0 | 0 | 9.0 | 17.0 |
| return_transit | location_id=central | 37 | 36 | 0 | 1 | 7.0 | 18.0 |
| return_transit | location_id=east | 35 | 34 | 0 | 1 | 10.0 | 18.0 |
| return_transit | location_id=west | 38 | 36 | 0 | 2 | 13.0 | 18.0 |
| release_delay | overall=all | 106 | 97 | 1 | 8 | 7.0 | 12.0 |
| release_delay | channel=owned_listing | 84 | 75 | 1 | 8 | 7.0 | not reached |
| release_delay | channel=third_party_listing | 22 | 22 | 0 | 0 | 8.0 | 12.0 |
| release_delay | contractor_id=CONTRACTOR-01 | 28 | 27 | 0 | 1 | 8.0 | 12.0 |
| release_delay | contractor_id=CONTRACTOR-02 | 29 | 25 | 1 | 3 | 7.0 | not reached |
| release_delay | contractor_id=CONTRACTOR-03 | 21 | 20 | 0 | 1 | 7.0 | 11.0 |
| release_delay | contractor_id=CONTRACTOR-04 | 28 | 25 | 0 | 3 | 7.0 | not reached |
| release_delay | equipment_category=hospital_bed | 35 | 33 | 1 | 1 | 7.0 | 12.0 |
| release_delay | equipment_category=oxygen_concentrator | 35 | 32 | 0 | 3 | 7.0 | 12.0 |
| release_delay | equipment_category=wheelchair | 36 | 32 | 0 | 4 | 9.0 | not reached |
| release_delay | model_name=HOSPITAL_BED-MODEL-1 | 13 | 13 | 0 | 0 | 6.0 | 12.0 |
| release_delay | model_name=HOSPITAL_BED-MODEL-2 | 22 | 20 | 1 | 1 | 7.0 | 10.0 |
| release_delay | model_name=OXYGEN_CONCENTRATOR-MODEL-1 | 18 | 18 | 0 | 0 | 7.0 | 12.0 |
| release_delay | model_name=OXYGEN_CONCENTRATOR-MODEL-2 | 17 | 14 | 0 | 3 | 7.0 | not reached |
| release_delay | model_name=WHEELCHAIR-MODEL-1 | 18 | 16 | 0 | 2 | 8.0 | not reached |
| release_delay | model_name=WHEELCHAIR-MODEL-2 | 18 | 16 | 0 | 2 | 9.0 | not reached |
| release_delay | location_id=central | 36 | 33 | 0 | 3 | 7.0 | 12.0 |
| release_delay | location_id=east | 34 | 33 | 0 | 1 | 6.0 | 12.0 |
| release_delay | location_id=west | 36 | 31 | 1 | 4 | 9.0 | not reached |
| contractor_turnaround | overall=all | 119 | 110 | 0 | 9 | 96.0 | 160.0 |
| contractor_turnaround | channel=owned_listing | 96 | 88 | 0 | 8 | 103.0 | 164.0 |
| contractor_turnaround | channel=third_party_listing | 23 | 22 | 0 | 1 | 84.0 | 121.0 |
| contractor_turnaround | contractor_id=CONTRACTOR-01 | 29 | 28 | 0 | 1 | 77.0 | 153.0 |
| contractor_turnaround | contractor_id=CONTRACTOR-02 | 33 | 30 | 0 | 3 | 86.0 | 160.0 |
| contractor_turnaround | contractor_id=CONTRACTOR-03 | 26 | 22 | 0 | 4 | 109.0 | not reached |
| contractor_turnaround | contractor_id=CONTRACTOR-04 | 31 | 30 | 0 | 1 | 87.0 | 135.0 |
| contractor_turnaround | equipment_category=hospital_bed | 40 | 36 | 0 | 4 | 87.0 | 151.0 |
| contractor_turnaround | equipment_category=oxygen_concentrator | 40 | 38 | 0 | 2 | 94.0 | 154.0 |
| contractor_turnaround | equipment_category=wheelchair | 39 | 36 | 0 | 3 | 107.0 | 164.0 |
| contractor_turnaround | model_name=HOSPITAL_BED-MODEL-1 | 17 | 13 | 0 | 4 | 96.0 | not reached |
| contractor_turnaround | model_name=HOSPITAL_BED-MODEL-2 | 23 | 23 | 0 | 0 | 83.0 | 134.0 |
| contractor_turnaround | model_name=OXYGEN_CONCENTRATOR-MODEL-1 | 19 | 19 | 0 | 0 | 94.0 | 153.0 |
| contractor_turnaround | model_name=OXYGEN_CONCENTRATOR-MODEL-2 | 21 | 19 | 0 | 2 | 103.0 | 160.0 |
| contractor_turnaround | model_name=WHEELCHAIR-MODEL-1 | 19 | 18 | 0 | 1 | 107.0 | 164.0 |
| contractor_turnaround | model_name=WHEELCHAIR-MODEL-2 | 20 | 18 | 0 | 2 | 104.0 | 151.0 |
| contractor_turnaround | location_id=central | 40 | 37 | 0 | 3 | 101.0 | 148.0 |
| contractor_turnaround | location_id=east | 37 | 35 | 0 | 2 | 104.0 | 160.0 |
| contractor_turnaround | location_id=west | 42 | 38 | 0 | 4 | 85.0 | 164.0 |
| end_to_end_unavailability | overall=all | 185 | 97 | 45 | 43 | 193.0 | not reached |
| end_to_end_unavailability | channel=owned_listing | 148 | 75 | 34 | 39 | 201.0 | not reached |
| end_to_end_unavailability | channel=third_party_listing | 37 | 22 | 11 | 4 | 153.0 | not reached |
| end_to_end_unavailability | contractor_id=all | 29 | 0 | 16 | 13 | not reached | not reached |
| end_to_end_unavailability | contractor_id=CONTRACTOR-01 | 38 | 27 | 8 | 3 | 162.0 | not reached |
| end_to_end_unavailability | contractor_id=CONTRACTOR-02 | 42 | 25 | 5 | 12 | 177.0 | not reached |
| end_to_end_unavailability | contractor_id=CONTRACTOR-03 | 36 | 20 | 8 | 8 | 163.0 | not reached |
| end_to_end_unavailability | contractor_id=CONTRACTOR-04 | 40 | 25 | 8 | 7 | 176.0 | not reached |
| end_to_end_unavailability | equipment_category=hospital_bed | 62 | 33 | 13 | 16 | 176.0 | not reached |
| end_to_end_unavailability | equipment_category=oxygen_concentrator | 62 | 32 | 17 | 13 | 201.0 | not reached |
| end_to_end_unavailability | equipment_category=wheelchair | 61 | 32 | 15 | 14 | 193.0 | not reached |
| end_to_end_unavailability | model_name=HOSPITAL_BED-MODEL-1 | 31 | 13 | 8 | 10 | not reached | not reached |
| end_to_end_unavailability | model_name=HOSPITAL_BED-MODEL-2 | 31 | 20 | 5 | 6 | 154.0 | not reached |
| end_to_end_unavailability | model_name=OXYGEN_CONCENTRATOR-MODEL-1 | 31 | 18 | 11 | 2 | 177.0 | not reached |
| end_to_end_unavailability | model_name=OXYGEN_CONCENTRATOR-MODEL-2 | 31 | 14 | 6 | 11 | not reached | not reached |
| end_to_end_unavailability | model_name=WHEELCHAIR-MODEL-1 | 31 | 16 | 7 | 8 | 216.0 | not reached |
| end_to_end_unavailability | model_name=WHEELCHAIR-MODEL-2 | 30 | 16 | 8 | 6 | 189.0 | not reached |
| end_to_end_unavailability | location_id=central | 63 | 33 | 14 | 16 | 188.0 | not reached |
| end_to_end_unavailability | location_id=east | 60 | 33 | 16 | 11 | 178.0 | not reached |
| end_to_end_unavailability | location_id=west | 62 | 31 | 15 | 16 | 216.0 | not reached |

## Cost data quality

- linked_cost_event_count: 72
- unlinked_cost_event_count: 0
- included_actual_cost_record_count: 72
- excluded_estimate_record_count: 0
- excluded_missing_transaction_id_count: 0
- excluded_duplicate_transaction_record_count: 0
- duplicate_transaction_id_count: 0

## Interpretation warnings

- Estimates are descriptive associations, not causal contractor effects.
- Aalen-Johansen estimates rely on non-informative right censoring within each reported group.
- Group-specific cumulative incidences are not contractor rankings; follow-up and case mix may differ.
- Rework outputs are explicit observed counts, not follow-up-adjusted rework rates.
- No contractor capacity, technician assignment, queue, or repair execution is optimized.
- Small stage group: stage=response_delay, contractor_id=None, n=29; interpret cautiously.
- Small stage group: stage=handover_delay, channel='third_party_listing', n=23; interpret cautiously.
- Small stage group: stage=handover_delay, contractor_id='CONTRACTOR-01', n=29; interpret cautiously.
- Small stage group: stage=handover_delay, contractor_id='CONTRACTOR-03', n=28; interpret cautiously.
- Small stage group: stage=handover_delay, model_name='HOSPITAL_BED-MODEL-1', n=17; interpret cautiously.
- Small stage group: stage=handover_delay, model_name='HOSPITAL_BED-MODEL-2', n=24; interpret cautiously.
- Small stage group: stage=handover_delay, model_name='OXYGEN_CONCENTRATOR-MODEL-1', n=20; interpret cautiously.
- Small stage group: stage=handover_delay, model_name='OXYGEN_CONCENTRATOR-MODEL-2', n=22; interpret cautiously.
- Small stage group: stage=handover_delay, model_name='WHEELCHAIR-MODEL-1', n=20; interpret cautiously.
- Small stage group: stage=handover_delay, model_name='WHEELCHAIR-MODEL-2', n=21; interpret cautiously.
- Small stage group: stage=outbound_transit, channel='third_party_listing', n=23; interpret cautiously.
- Small stage group: stage=outbound_transit, contractor_id='CONTRACTOR-01', n=29; interpret cautiously.
- Small stage group: stage=outbound_transit, contractor_id='CONTRACTOR-03', n=28; interpret cautiously.
- Small stage group: stage=outbound_transit, model_name='HOSPITAL_BED-MODEL-1', n=17; interpret cautiously.
- Small stage group: stage=outbound_transit, model_name='HOSPITAL_BED-MODEL-2', n=24; interpret cautiously.
- Small stage group: stage=outbound_transit, model_name='OXYGEN_CONCENTRATOR-MODEL-1', n=20; interpret cautiously.
- Small stage group: stage=outbound_transit, model_name='OXYGEN_CONCENTRATOR-MODEL-2', n=22; interpret cautiously.
- Small stage group: stage=outbound_transit, model_name='WHEELCHAIR-MODEL-1', n=20; interpret cautiously.
- Small stage group: stage=outbound_transit, model_name='WHEELCHAIR-MODEL-2', n=21; interpret cautiously.
- Small stage group: stage=contractor_queue, channel='third_party_listing', n=23; interpret cautiously.
- Small stage group: stage=contractor_queue, contractor_id='CONTRACTOR-01', n=29; interpret cautiously.
- Small stage group: stage=contractor_queue, contractor_id='CONTRACTOR-03', n=26; interpret cautiously.
- Small stage group: stage=contractor_queue, model_name='HOSPITAL_BED-MODEL-1', n=17; interpret cautiously.
- Small stage group: stage=contractor_queue, model_name='HOSPITAL_BED-MODEL-2', n=23; interpret cautiously.
- Small stage group: stage=contractor_queue, model_name='OXYGEN_CONCENTRATOR-MODEL-1', n=19; interpret cautiously.
- Small stage group: stage=contractor_queue, model_name='OXYGEN_CONCENTRATOR-MODEL-2', n=21; interpret cautiously.
- Small stage group: stage=contractor_queue, model_name='WHEELCHAIR-MODEL-1', n=19; interpret cautiously.
- Small stage group: stage=contractor_queue, model_name='WHEELCHAIR-MODEL-2', n=20; interpret cautiously.
- Small stage group: stage=repair_duration, channel='third_party_listing', n=23; interpret cautiously.
- Small stage group: stage=repair_duration, contractor_id='CONTRACTOR-01', n=29; interpret cautiously.
- Small stage group: stage=repair_duration, contractor_id='CONTRACTOR-03', n=24; interpret cautiously.
- Small stage group: stage=repair_duration, model_name='HOSPITAL_BED-MODEL-1', n=15; interpret cautiously.
- Small stage group: stage=repair_duration, model_name='HOSPITAL_BED-MODEL-2', n=23; interpret cautiously.
- Small stage group: stage=repair_duration, model_name='OXYGEN_CONCENTRATOR-MODEL-1', n=19; interpret cautiously.
- Small stage group: stage=repair_duration, model_name='OXYGEN_CONCENTRATOR-MODEL-2', n=21; interpret cautiously.
- Small stage group: stage=repair_duration, model_name='WHEELCHAIR-MODEL-1', n=19; interpret cautiously.
- Small stage group: stage=repair_duration, model_name='WHEELCHAIR-MODEL-2', n=18; interpret cautiously.
- Small stage group: stage=contractor_post_repair_delay, channel='third_party_listing', n=22; interpret cautiously.
- Small stage group: stage=contractor_post_repair_delay, contractor_id='CONTRACTOR-01', n=28; interpret cautiously.
- Small stage group: stage=contractor_post_repair_delay, contractor_id='CONTRACTOR-03', n=22; interpret cautiously.
- Small stage group: stage=contractor_post_repair_delay, model_name='HOSPITAL_BED-MODEL-1', n=13; interpret cautiously.
- Small stage group: stage=contractor_post_repair_delay, model_name='HOSPITAL_BED-MODEL-2', n=23; interpret cautiously.
- Small stage group: stage=contractor_post_repair_delay, model_name='OXYGEN_CONCENTRATOR-MODEL-1', n=19; interpret cautiously.
- Small stage group: stage=contractor_post_repair_delay, model_name='OXYGEN_CONCENTRATOR-MODEL-2', n=20; interpret cautiously.
- Small stage group: stage=contractor_post_repair_delay, model_name='WHEELCHAIR-MODEL-1', n=18; interpret cautiously.
- Small stage group: stage=contractor_post_repair_delay, model_name='WHEELCHAIR-MODEL-2', n=18; interpret cautiously.
- Small stage group: stage=return_transit, channel='third_party_listing', n=22; interpret cautiously.
- Small stage group: stage=return_transit, contractor_id='CONTRACTOR-01', n=28; interpret cautiously.
- Small stage group: stage=return_transit, contractor_id='CONTRACTOR-03', n=22; interpret cautiously.
- Small stage group: stage=return_transit, model_name='HOSPITAL_BED-MODEL-1', n=13; interpret cautiously.
- Small stage group: stage=return_transit, model_name='HOSPITAL_BED-MODEL-2', n=23; interpret cautiously.
- Small stage group: stage=return_transit, model_name='OXYGEN_CONCENTRATOR-MODEL-1', n=19; interpret cautiously.
- Small stage group: stage=return_transit, model_name='OXYGEN_CONCENTRATOR-MODEL-2', n=19; interpret cautiously.
- Small stage group: stage=return_transit, model_name='WHEELCHAIR-MODEL-1', n=18; interpret cautiously.
- Small stage group: stage=return_transit, model_name='WHEELCHAIR-MODEL-2', n=18; interpret cautiously.
- Small stage group: stage=release_delay, channel='third_party_listing', n=22; interpret cautiously.
- Small stage group: stage=release_delay, contractor_id='CONTRACTOR-01', n=28; interpret cautiously.
- Small stage group: stage=release_delay, contractor_id='CONTRACTOR-02', n=29; interpret cautiously.
- Small stage group: stage=release_delay, contractor_id='CONTRACTOR-03', n=21; interpret cautiously.
- Small stage group: stage=release_delay, contractor_id='CONTRACTOR-04', n=28; interpret cautiously.
- Small stage group: stage=release_delay, model_name='HOSPITAL_BED-MODEL-1', n=13; interpret cautiously.
- Small stage group: stage=release_delay, model_name='HOSPITAL_BED-MODEL-2', n=22; interpret cautiously.
- Small stage group: stage=release_delay, model_name='OXYGEN_CONCENTRATOR-MODEL-1', n=18; interpret cautiously.
- Small stage group: stage=release_delay, model_name='OXYGEN_CONCENTRATOR-MODEL-2', n=17; interpret cautiously.
- Small stage group: stage=release_delay, model_name='WHEELCHAIR-MODEL-1', n=18; interpret cautiously.
- Small stage group: stage=release_delay, model_name='WHEELCHAIR-MODEL-2', n=18; interpret cautiously.
- Small stage group: stage=contractor_turnaround, channel='third_party_listing', n=23; interpret cautiously.
- Small stage group: stage=contractor_turnaround, contractor_id='CONTRACTOR-01', n=29; interpret cautiously.
- Small stage group: stage=contractor_turnaround, contractor_id='CONTRACTOR-03', n=26; interpret cautiously.
- Small stage group: stage=contractor_turnaround, model_name='HOSPITAL_BED-MODEL-1', n=17; interpret cautiously.
- Small stage group: stage=contractor_turnaround, model_name='HOSPITAL_BED-MODEL-2', n=23; interpret cautiously.
- Small stage group: stage=contractor_turnaround, model_name='OXYGEN_CONCENTRATOR-MODEL-1', n=19; interpret cautiously.
- Small stage group: stage=contractor_turnaround, model_name='OXYGEN_CONCENTRATOR-MODEL-2', n=21; interpret cautiously.
- Small stage group: stage=contractor_turnaround, model_name='WHEELCHAIR-MODEL-1', n=19; interpret cautiously.
- Small stage group: stage=contractor_turnaround, model_name='WHEELCHAIR-MODEL-2', n=20; interpret cautiously.
- Small stage group: stage=end_to_end_unavailability, contractor_id=None, n=29; interpret cautiously.
- Cost amounts are reported as recorded; quantity is not applied because CostEventRecord does not define amount_toman as unit price or line total.
- Transaction-ID deduplication cannot detect duplicate representations that use different transaction IDs.

Synthetic data validates software mechanics only. Use real, privacy-safe, source-reconciled records before drawing provider or marketplace conclusions.
