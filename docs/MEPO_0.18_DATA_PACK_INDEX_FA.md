# MEPO 0.18 — فهرست بستهٔ داده

بستهٔ نسخهٔ ۰.۱۸ شامل قالب‌های قدیمی داده و Schemaها به‌علاوهٔ ورودی اختیاری اقتصاد چرخهٔ عمر دارایی است.

## فایل جدید

`data/templates/integrated_operations/asset_lifecycle_profiles_template.csv`

برای هر دارایی ملکی یک ردیف با قیمت خرید، نصب، عمر مفید، ارزش باقیمانده، نرخ تنزیل، نگهداری، تعمیر، بیمه، خواب، هزینهٔ فرصت خواب و هزینهٔ دفع ثبت می‌شود. این فایل فقط برای تحلیلگر است، نه ثبت روزانهٔ عملیات.

اگر فایل وجود نداشته باشد یا بدون ردیف باشد، مدل در حالت قدیمی `legacy_capex` باقی می‌ماند. اگر ردیف دارد، تمام گزینه‌های خرید باید پروفایل متناظر داشته باشند و هزینهٔ خرید با acquisition profile تطبیق داده می‌شود.

## Schemaهای جدید

- `schemas/economics/asset_lifecycle_profile.schema.json`
- `schemas/economics/asset_lifecycle_valuation.schema.json`
- `schemas/economics/asset_lifecycle_valuation_report.schema.json`
- نسخه‌های مدل lifecycle در `schemas/integrated_operations/` نیز برای استفادهٔ مستقیم منتشر شده‌اند.

## خروجی‌های نمونه

- `outputs/0.18/asset_lifecycle_demo/integrated_operations_plan.json`
- `outputs/0.18/asset_lifecycle_demo/lifecycle_valuation_report.json`
- `outputs/0.18/asset_lifecycle_demo/lifecycle_valuations.csv`
- `outputs/0.18/asset_lifecycle_demo/purchase_decisions.csv`

تمام مقادیر نمونه synthetic هستند و دادهٔ بازار، پیش‌بینی یا توصیهٔ سرمایه‌گذاری نیستند.

## راهنمایی

- `docs/MEPO_0.18_ASSET_LIFECYCLE_ECONOMICS.md`
- `docs/MEPO_0.18_TEAM_DATA_HANDOFF_FA.md`
- `docs/MEPO_0.18_ACCEPTANCE_CRITERIA.md`
- `docs/MEPO_0.18_TEST_RESULTS.md`
