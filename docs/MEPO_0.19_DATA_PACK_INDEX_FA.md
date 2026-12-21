# فهرست بستهٔ داده MEPO 0.19

## فایل‌هایی که تیم عملیات باید تکمیل کند

1. `asset_registry_template.csv` — یک ردیف برای هر دستگاه فیزیکی؛ `first_listed_at` و در صورت نیاز `retired_at` اهمیت دارند.
2. `asset_service_events_template.csv` — یک ردیف برای هر اپیزود واقعی تعمیر/سرویس، با زمان‌های timezone-aware و وضعیت completed/ongoing/cancelled.

این دو قالب از نسخه‌های قبلی موجودند؛ نسخهٔ ۰.۱۹ قالب عملیاتی جدید اجباری به آن‌ها اضافه نمی‌کند.

## فایل‌های مخصوص تحلیلگر

- `maintenance_options_template.csv` — گزینه‌های ادامه استفاده، تعمیر و جایگزینی برای هر دستگاه.
- `maintenance_decision_metadata_template.json` — افق، ساعت کار ماهانه، نرخ تنزیل، حداقل دسترس‌پذیری و provenance.

نرخ خرابی بعد از تعمیر/تعویض، هزینهٔ تعمیر، هزینهٔ فرصت خواب، ارزش باقیمانده و زمان downtime باید مستند باشند. این فیلدها را تیم عملیات از روی حدس پر نمی‌کند.

## JSON Schemaهای اضافه‌شده

- `asset_reliability_estimate.schema.json`
- `asset_reliability_group_estimate.schema.json`
- `asset_reliability_run_report.schema.json`
- `asset_reliability_output.schema.json`
- `maintenance_alternative.schema.json`
- `maintenance_decision_scenario.schema.json`
- `maintenance_option_evaluation.schema.json`
- `asset_maintenance_decision.schema.json`
- `maintenance_decision_report.schema.json`

## خروجی‌های نمونه

مسیر `outputs/0.19/reliability_maintenance/` شامل گزارش reliability، تخمین هر دارایی، خلاصهٔ گروهی، ارزیابی گزینه‌های نگهداری و نمونهٔ تصمیم تعمیر است. تمام رکوردها و مفروضات این دمو مصنوعی‌اند.
