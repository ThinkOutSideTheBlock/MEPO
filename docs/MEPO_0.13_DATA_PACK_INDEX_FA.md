# فهرست بستهٔ دادهٔ MEPO 0.13

این بسته برای برنامه‌ریز و تحلیلگر لجستیک است. فایل‌های جدید ۰.۱۳ ورودی سناریوی برنامه‌ریزی هستند، نه فرم ثبت روزانهٔ مشتری.

## قالب‌های جدید

- `physical_assets_template.csv`: یک ردیف به‌ازای هر تجهیز فیزیکی یکتا.
- `zone_coordinates_template.csv`: مختصات مراکز مناطق ناشناس.
- `transfer_lanes_template.csv`: مسیرهای مجاز یک‌طرفه و حداقل زمان جابه‌جایی.
- `vehicle_fleet_template.csv`: ظرفیت، شیفت و هزینهٔ ناوگان همگن.
- `directed_travel_matrix_template.csv`: ماتریس زمان/مسافت جهت‌دار اختیاری؛ در صورت استفاده باید کامل باشد.
- `scenario_metadata_template.json`: شناسه و منشأ سناریو، تاریخ شروع، دستهٔ تجهیز، موجودی اولیه و دپو.

## ورودی‌های قبلی مورد نیاز

- خروجی JSON مدل تجمیعی ۰.۱۲ (`geographic_rebalancing_plan.json`).
- رجیستری دارایی فیزیکی باید با موجودی اولیهٔ همان خروجی دقیقاً reconcile شود.
- فایل `scheduled_asset_transfers_template.csv` در پوشهٔ شبیه‌سازی، ستون اختیاری جدید `asset_lock_time_hours` دارد. این زمان شروع بارگیری و قفل‌شدن تجهیز است؛ `departure_time_hours` خروج خودرو و `planned_arrival_time_hours` پایان تخلیه در مقصد است.

## ساختار فایل‌ها

- `data/templates/vehicle_routing/`: شش قالب جدید و راهنمای فارسی.
- `data/templates/simulation/`: قالب برنامهٔ زمان‌بندی با فیلد زمان قفل دارایی.
- `schemas/vehicle_routing/`: قراردادهای سناریو، خروجی، دارایی، منطقه، lane، arc و route task.
- `schemas/simulation/scheduled_asset_transfer.schema.json`: قرارداد زمان‌بندی به‌روزشده.
- `docs/MEPO_0.13_*.md`: مشخصات، handoff فارسی، معیارهای پذیرش و نتایج تست.

تمام مثال‌های همراه بسته synthetic هستند. برای دادهٔ واقعی فقط نسخهٔ de-identified و تأییدشدهٔ ورودی‌ها را استفاده کنید.
