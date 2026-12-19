from pathlib import Path
import csv

ROOT = Path(__file__).parent / 'data' / 'synthetic'
ROOT.mkdir(parents=True, exist_ok=True)

def write(name, rows):
    fieldnames = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with (ROOT / name).open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader(); w.writerows(rows)

owners = [
    {"owner_id":"OWN-PLATFORM","owner_type":"platform","verification_status":"verified","home_location_id":"DEPOT","active":1},
    {"owner_id":"OWN-A","owner_type":"independent","verification_status":"verified","home_location_id":"LOC-OWN-A","active":1},
    {"owner_id":"OWN-B","owner_type":"independent","verification_status":"verified","home_location_id":"LOC-OWN-B","active":1},
    {"owner_id":"OWN-C","owner_type":"independent","verification_status":"verified","home_location_id":"LOC-OWN-C","active":1},
]
write('owners.csv', owners)

locations = [
    {"location_id":"DEPOT","label":"Platform depot","x_km":0.0,"y_km":0.0,"region":"central"},
    {"location_id":"LOC-OWN-A","label":"Owner A location","x_km":4.0,"y_km":2.0,"region":"east"},
    {"location_id":"LOC-OWN-B","label":"Owner B location","x_km":-3.0,"y_km":1.0,"region":"west"},
    {"location_id":"LOC-OWN-C","label":"Owner C location","x_km":2.0,"y_km":-4.0,"region":"south"},
]
# Synthetic customer and task locations
coords = [
    ("LOC-C01", 6.0, 1.0, "east"), ("LOC-C02", -4.0, 2.0, "west"),
    ("LOC-C03", 2.0, -5.0, "south"), ("LOC-C04", -2.0, 5.0, "north"),
    ("LOC-C05", 5.0, 4.0, "east"), ("LOC-C06", -6.0, -2.0, "west"),
    ("LOC-C07", 1.0, -3.0, "south"), ("LOC-C08", 3.0, 6.0, "north"),
    ("LOC-C09", -1.0, -6.0, "south"), ("LOC-C10", 7.0, -2.0, "east"),
    ("LOC-C11", -5.0, 5.0, "west"), ("LOC-C12", 4.0, -6.0, "south"),
    ("LOC-C13", 0.0, 7.0, "north"), ("LOC-C14", -7.0, 1.0, "west"),
    ("LOC-C15", 6.0, 6.0, "north"), ("LOC-C16", -2.0, -4.0, "south"),
]
for lid, x, y, reg in coords:
    locations.append({"location_id":lid,"label":lid,"x_km":x,"y_km":y,"region":reg})
write('locations.csv', locations)

assets = [
    {"asset_id":"AST-001","owner_id":"OWN-PLATFORM","ownership_type":"owned","equipment_type":"bilirubin_device","model":"BILI-HOME-A","location_id":"DEPOT","verification_status":"verified","operational_status":"available","capability_tags":"home_phototherapy;LED;newborn_use","capacity_units":2,"prep_buffer_hours":3,"owner_daily_price_toman":"","region":"central"},
    {"asset_id":"AST-002","owner_id":"OWN-A","ownership_type":"third_party","equipment_type":"bilirubin_device","model":"BILI-HOME-B","location_id":"LOC-OWN-A","verification_status":"verified","operational_status":"available","capability_tags":"home_phototherapy;LED;newborn_use","capacity_units":2,"prep_buffer_hours":3,"owner_daily_price_toman":300000,"region":"east"},
    {"asset_id":"AST-003","owner_id":"OWN-B","ownership_type":"third_party","equipment_type":"bilirubin_device","model":"BILI-HOME-C","location_id":"LOC-OWN-B","verification_status":"verified","operational_status":"available","capability_tags":"home_phototherapy;LED;newborn_use","capacity_units":2,"prep_buffer_hours":3,"owner_daily_price_toman":285000,"region":"west"},
    {"asset_id":"AST-004","owner_id":"OWN-C","ownership_type":"third_party","equipment_type":"bilirubin_device","model":"BILI-HOME-D","location_id":"LOC-OWN-C","verification_status":"verified","operational_status":"available","capability_tags":"home_phototherapy;LED;newborn_use","capacity_units":2,"prep_buffer_hours":3,"owner_daily_price_toman":310000,"region":"south"},
    {"asset_id":"AST-005","owner_id":"OWN-A","ownership_type":"third_party","equipment_type":"bilirubin_device","model":"BILI-HOME-E","location_id":"LOC-OWN-A","verification_status":"verified","operational_status":"available","capability_tags":"home_phototherapy;LED;newborn_use","capacity_units":2,"prep_buffer_hours":3,"owner_daily_price_toman":295000,"region":"east"},
    {"asset_id":"AST-006","owner_id":"OWN-PLATFORM","ownership_type":"owned","equipment_type":"hospital_bed","model":"BED-ELECTRIC-A","location_id":"DEPOT","verification_status":"verified","operational_status":"available","capability_tags":"electric_bed;adjustable_height;side_rails","capacity_units":5,"prep_buffer_hours":8,"owner_daily_price_toman":"","region":"central"},
    {"asset_id":"AST-007","owner_id":"OWN-B","ownership_type":"third_party","equipment_type":"hospital_bed","model":"BED-ELECTRIC-B","location_id":"LOC-OWN-B","verification_status":"verified","operational_status":"available","capability_tags":"electric_bed;adjustable_height;side_rails","capacity_units":5,"prep_buffer_hours":8,"owner_daily_price_toman":180000,"region":"west"},
    {"asset_id":"AST-008","owner_id":"OWN-C","ownership_type":"third_party","equipment_type":"hospital_bed","model":"BED-MANUAL-A","location_id":"LOC-OWN-C","verification_status":"verified","operational_status":"available","capability_tags":"manual_bed;adjustable_height;side_rails","capacity_units":5,"prep_buffer_hours":8,"owner_daily_price_toman":145000,"region":"south"},
    {"asset_id":"AST-009","owner_id":"OWN-PLATFORM","ownership_type":"owned","equipment_type":"wheelchair","model":"WC-FOLD-A","location_id":"DEPOT","verification_status":"verified","operational_status":"available","capability_tags":"manual_wheelchair;foldable;adult","capacity_units":1,"prep_buffer_hours":2,"owner_daily_price_toman":"","region":"central"},
    {"asset_id":"AST-010","owner_id":"OWN-C","ownership_type":"third_party","equipment_type":"wheelchair","model":"WC-FOLD-B","location_id":"LOC-OWN-C","verification_status":"pending","operational_status":"available","capability_tags":"manual_wheelchair;foldable;adult","capacity_units":1,"prep_buffer_hours":2,"owner_daily_price_toman":65000,"region":"south"},
]
# Routing load is a separate physical-capacity measure. Keep legacy capacity_units
# for compatibility, but make the vehicle-load interpretation explicit.
for asset in assets:
    asset['vehicle_load_units'] = asset['capacity_units']
    asset['pre_start_buffer_hours'] = 0.0
write('assets.csv', assets)

existing = [
    {"booking_id":"EX-001","asset_id":"AST-001","start":"2027-01-05T09:00:00","end":"2027-01-08T09:00:00","status":"confirmed"},
    {"booking_id":"EX-002","asset_id":"AST-002","start":"2027-01-05T10:00:00","end":"2027-01-09T10:00:00","status":"confirmed"},
    {"booking_id":"EX-003","asset_id":"AST-006","start":"2027-01-05T08:00:00","end":"2027-01-12T08:00:00","status":"confirmed"},
    {"booking_id":"EX-004","asset_id":"AST-009","start":"2027-01-05T08:00:00","end":"2027-01-07T08:00:00","status":"confirmed"},
    {"booking_id":"EX-005","asset_id":"AST-007","start":"2027-01-06T09:00:00","end":"2027-01-10T09:00:00","status":"confirmed"},
]
write('existing_bookings.csv', existing)

# 20 requests, including deliberate overlap / verification / type mismatch cases.
req_specs = [
    ("REQ-001","AST-001","2027-01-09T09:00:00","2027-01-11T09:00:00","home_phototherapy","LOC-C01","2027-01-09T09:00:00","2027-01-09T12:00:00"),
    ("REQ-002","AST-002","2027-01-08T10:00:00","2027-01-10T10:00:00","home_phototherapy","LOC-C02","2027-01-08T09:00:00","2027-01-08T13:00:00"),
    ("REQ-003","AST-003","2027-01-10T09:00:00","2027-01-13T09:00:00","home_phototherapy","LOC-C03","2027-01-10T09:00:00","2027-01-10T14:00:00"),
    ("REQ-004","AST-004","2027-01-08T08:00:00","2027-01-12T08:00:00","home_phototherapy","LOC-C04","2027-01-08T09:00:00","2027-01-08T14:00:00"),
    ("REQ-005","AST-005","2027-01-12T10:00:00","2027-01-15T10:00:00","home_phototherapy","LOC-C05","2027-01-12T10:00:00","2027-01-12T14:00:00"),
    ("REQ-006","AST-006","2027-01-13T08:00:00","2027-01-18T08:00:00","electric_bed","LOC-C06","2027-01-13T08:00:00","2027-01-13T15:00:00"),
    ("REQ-007","AST-007","2027-01-11T10:00:00","2027-01-16T10:00:00","electric_bed","LOC-C07","2027-01-11T10:00:00","2027-01-11T15:00:00"),
    ("REQ-008","AST-008","2027-01-08T09:00:00","2027-01-12T09:00:00","manual_bed","LOC-C08","2027-01-08T09:00:00","2027-01-08T15:00:00"),
    ("REQ-009","AST-009","2027-01-08T09:00:00","2027-01-10T09:00:00","manual_wheelchair","LOC-C09","2027-01-08T09:00:00","2027-01-08T12:00:00"),
    ("REQ-010","AST-010","2027-01-12T09:00:00","2027-01-15T09:00:00","manual_wheelchair","LOC-C10","2027-01-12T09:00:00","2027-01-12T13:00:00"),
    ("REQ-011","AST-001","2027-01-12T09:00:00","2027-01-14T09:00:00","home_phototherapy","LOC-C11","2027-01-12T09:00:00","2027-01-12T14:00:00"),
    ("REQ-012","AST-002","2027-01-11T10:00:00","2027-01-14T10:00:00","home_phototherapy","LOC-C12","2027-01-11T10:00:00","2027-01-11T14:00:00"),
    ("REQ-013","AST-003","2027-01-14T09:00:00","2027-01-17T09:00:00","home_phototherapy","LOC-C13","2027-01-14T09:00:00","2027-01-14T15:00:00"),
    ("REQ-014","AST-004","2027-01-16T09:00:00","2027-01-20T09:00:00","home_phototherapy","LOC-C14","2027-01-16T09:00:00","2027-01-16T14:00:00"),
    ("REQ-015","AST-005","2027-01-17T09:00:00","2027-01-20T09:00:00","home_phototherapy","LOC-C15","2027-01-17T09:00:00","2027-01-17T14:00:00"),
    ("REQ-016","AST-006","2027-01-20T09:00:00","2027-01-25T09:00:00","electric_bed","LOC-C16","2027-01-20T09:00:00","2027-01-20T15:00:00"),
    ("REQ-017","AST-007","2027-01-17T10:00:00","2027-01-22T10:00:00","electric_bed","LOC-C01","2027-01-17T10:00:00","2027-01-17T15:00:00"),
    ("REQ-018","AST-008","2027-01-14T09:00:00","2027-01-18T09:00:00","electric_bed","LOC-C02","2027-01-14T09:00:00","2027-01-14T14:00:00"),
    ("REQ-019","AST-001","2027-01-06T09:00:00","2027-01-08T09:00:00","home_phototherapy","LOC-C03","2027-01-06T09:00:00","2027-01-06T14:00:00"),
    ("REQ-020","AST-009","2027-01-12T09:00:00","2027-01-14T09:00:00","manual_wheelchair","LOC-C04","2027-01-12T09:00:00","2027-01-12T14:00:00"),
]
requests = []
for bid, aid, start, end, cap, loc, wstart, wend in req_specs:
    requests.append({"booking_request_id":bid,"selected_asset_id":aid,"requested_start":start,"requested_end":end,"required_capability":cap,"customer_location_id":loc,"delivery_window_start":wstart,"delivery_window_end":wend,"created_at":"2027-01-01T08:00:00"})
write('booking_requests.csv', requests)

vehicles = [
    {"vehicle_id":"VEH-01","capacity_units":7,"shift_start_min":480,"shift_end_min":1020,"fixed_activation_cost_toman":120000,"cost_per_km_toman":4500,"driver_cost_per_hour_toman":90000},
    {"vehicle_id":"VEH-02","capacity_units":7,"shift_start_min":480,"shift_end_min":1020,"fixed_activation_cost_toman":120000,"cost_per_km_toman":4500,"driver_cost_per_hour_toman":90000},
    {"vehicle_id":"VEH-03","capacity_units":7,"shift_start_min":480,"shift_end_min":1020,"fixed_activation_cost_toman":120000,"cost_per_km_toman":4500,"driver_cost_per_hour_toman":90000},
]
write('vehicles.csv', vehicles)

confirmed_rentals = [
    {"booking_id":"BOOK-DEL-01","asset_id":"AST-002","customer_location_id":"LOC-C01","rental_start":"2027-01-05T09:00:00","rental_end":"2027-01-10T09:00:00","status":"confirmed","source_pickup_earliest_min":480,"source_pickup_latest_min":600,"delivery_earliest_min":540,"delivery_latest_min":690,"source_pickup_service_min":15,"delivery_service_min":20,"route_load_units":1},
    {"booking_id":"BOOK-DEL-02","asset_id":"AST-003","customer_location_id":"LOC-C02","rental_start":"2027-01-05T10:00:00","rental_end":"2027-01-12T10:00:00","status":"confirmed","source_pickup_earliest_min":480,"source_pickup_latest_min":610,"delivery_earliest_min":540,"delivery_latest_min":700,"source_pickup_service_min":15,"delivery_service_min":20,"route_load_units":1},
    {"booking_id":"BOOK-DEL-03","asset_id":"AST-004","customer_location_id":"LOC-C03","rental_start":"2027-01-05T11:00:00","rental_end":"2027-01-17T11:00:00","status":"confirmed","source_pickup_earliest_min":480,"source_pickup_latest_min":630,"delivery_earliest_min":540,"delivery_latest_min":720,"source_pickup_service_min":15,"delivery_service_min":20,"route_load_units":1},
    {"booking_id":"BOOK-RET-01","asset_id":"AST-007","customer_location_id":"LOC-C04","rental_start":"2026-12-31T09:00:00","rental_end":"2027-01-05T10:00:00","status":"confirmed","customer_pickup_earliest_min":540,"customer_pickup_latest_min":780,"asset_return_earliest_min":630,"asset_return_latest_min":850,"customer_pickup_service_min":15,"asset_return_service_min":10,"route_load_units":1},
    {"booking_id":"BOOK-RET-02","asset_id":"AST-008","customer_location_id":"LOC-C05","rental_start":"2026-12-29T12:00:00","rental_end":"2027-01-05T12:00:00","status":"confirmed","customer_pickup_earliest_min":660,"customer_pickup_latest_min":900,"asset_return_earliest_min":720,"asset_return_latest_min":960,"customer_pickup_service_min":15,"asset_return_service_min":10,"route_load_units":1},
    {"booking_id":"BOOK-RET-03","asset_id":"AST-005","customer_location_id":"LOC-C06","rental_start":"2027-01-01T13:00:00","rental_end":"2027-01-05T13:00:00","status":"confirmed","customer_pickup_earliest_min":600,"customer_pickup_latest_min":840,"asset_return_earliest_min":720,"asset_return_latest_min":980,"customer_pickup_service_min":15,"asset_return_service_min":10,"route_load_units":1},
]
# Derive route load from each physical asset; do not hard-code an unrelated
# default of one unit for all equipment.
asset_load = {a['asset_id']: float(a['vehicle_load_units']) for a in assets}
for rental in confirmed_rentals:
    rental['route_load_units'] = asset_load[rental['asset_id']]
write('confirmed_rentals.csv', confirmed_rentals)

with (ROOT / 'availability_blocks.csv').open('w', newline='', encoding='utf-8-sig') as f:
    csv.DictWriter(f, fieldnames=['block_id','asset_id','start','end','reason','active']).writeheader()

print(f"Wrote synthetic dataset to {ROOT}")
