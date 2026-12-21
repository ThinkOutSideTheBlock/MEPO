# MEPO 0.20 — فهرست بستهٔ داده و مستندات

## موارد جدید نسخهٔ ۰.۲۰

| مسیر | کاربرد | نوع اطلاعات |
|---|---|---|
| `data/templates/simulation/asset_reliability_policies_template.csv` | سیاست خرابی/تعمیر برای یک Asset ID فیزیکی | ورودی سناریویی تحلیلگر |
| `data/templates/simulation/reliability_policy_economics_template.json` | هزینه تعمیر، مسئول پرداخت، مالک، تأخیر پاسخ و بازرسی پس از تعمیر | ورودی سناریویی تحلیلگر |
| `schemas/simulation/asset_reliability_policy.schema.json` | اعتبارسنجی هر سیاست خرابی/تعمیر | JSON Schema |
| `schemas/simulation/reliability_policy_economics_input.schema.json` | اعتبارسنجی ورودی اقتصادی adapter | JSON Schema |
| `examples/simulation/build_asset_reliability_policies.py` | تبدیل خروجی ۰.۱۹ به سیاست ۰.۲۰ | CLI تحلیلگر |
| `examples/simulation/run_reliability_aware_demo.py` | اجرای مقایسهٔ synthetic با/بدون خرابی و event trace | دمو نرم‌افزاری |

## ورودی‌های خام همچنان قبلی‌اند

برای ثبت واقعیت عملیاتی، تیم از همان `asset_registry_template.csv` و `asset_service_events_template.csv` استفاده می‌کند. در نسخهٔ ۰.۲۰ فرم ثبت رویداد جدید اجباری نشده است. شناسهٔ هر دستگاه باید بین رجیستری دارایی، Listing و رویدادهای سرویس پایدار و یکسان باشد.

## مرز مسئولیت تیم و تحلیلگر

- تیم عملیات: خرابی و سرویس واقعی، زمان شروع/پایان عدم‌دسترسی، وضعیت تعمیر، هزینهٔ سنددار، Asset ID و Owner ID غیرمستقیم را از منبع ثبت می‌کند.
- تحلیلگر: نرخ خرابی، کران اطمینان، تأخیر پاسخ، توزیع مدت تعمیر، هزینهٔ هر خرابی، مسئول پرداخت و بازرسی پس از تعمیر را به سیاست سناریو تبدیل می‌کند.
- ورودی‌های `integrated_operations/` و `simulation/` برای سناریو و آزمایش سیاست‌اند؛ جایگزین تاریخچهٔ خام سیستم عملیاتی نیستند.

## اجرای کامل نمونه

```bash
python -m examples.economics.run_reliability_maintenance_demo
python -m examples.simulation.build_asset_reliability_policies \
  --reliability-report outputs/0.19/reliability_maintenance/asset_reliability_report.json \
  --asset-estimates outputs/0.19/reliability_maintenance/asset_reliability_by_asset.csv \
  --policy-economics outputs/0.20/reliability_aware_demo/policy_economics_synthetic.json \
  --output outputs/0.20/reliability_aware_demo/asset_reliability_policies_from_0_19.json
python -m examples.simulation.run_reliability_aware_demo
```

تمام فایل‌های `outputs/0.20/reliability_aware_demo/` داده و خروجی مصنوعی‌اند. نرخ، هزینه، زمان پاسخ، سهم پرداخت مالک و تعداد رخدادها شواهد کسب‌وکار واقعی محسوب نمی‌شوند.

## فایل‌های مستندات

- `docs/MEPO_0.20_RELIABILITY_AWARE_OPERATIONAL_TWIN.md`
- `docs/MEPO_0.20_TEAM_DATA_HANDOFF_FA.md`
- `docs/MEPO_0.20_ACCEPTANCE_CRITERIA.md`
- `docs/MEPO_0.20_TEST_RESULTS.md`
- `data/templates/simulation/README_FA.md`

## نسخه و تعداد فایل‌ها

در مخزن ۰.۲۰ در زمان ساخت این بسته، ۴۹ قالب CSV، ۹ قالب JSON و ۱۰۵ JSON Schema وجود دارد. Data Pack فقط فایل‌های قالب، Schema، راهنمای مرتبط و مثال‌های synthetic را بسته‌بندی می‌کند؛ سورس کامل و Git Bundle جداگانه ارائه می‌شوند.
