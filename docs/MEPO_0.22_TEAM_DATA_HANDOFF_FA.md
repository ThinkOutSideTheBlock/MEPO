# MEPO 0.22 — راهنمای فارسی تیم داده و تحلیلگر

## خلاصهٔ کاربرد نسخه

نسخهٔ ۰.۲۲ دو قابلیت اضافه می‌کند:

1. ارزیابی وضعیت فعلی تجهیزات از روی شاخص وضعیت نرمال‌شده و تبدیل آن به ضریب خطر خرابی با پارامترهای مستند تحلیلگر.
2. زمان‌بندی مشترک نگهداری و سفارش قطعات یدکی؛ یعنی مدل هم‌زمان روز و تیم نگهداری، مقدار و زمان سفارش قطعه، زمان رسیدن و موجودی پایان هر روز را تعیین می‌کند.

این دو قابلیت جایگزین ثبت واقعی سرویس و تعمیر نیستند. خروجی‌های مصنوعی فقط برای تست نرم‌افزارند.

## ۱. دادهٔ وضعیت دارایی

### `condition_observations_template.csv`

هر ردیف یک مشاهدهٔ وضعیت برای یک `asset_id` است. ستون `degradation_index` از قبل باید نرمال شده باشد:

- صفر: وضعیت سالم؛
- یک: وضعیت بحرانی.

این فایل را از دادهٔ خام حسگر مستقیماً پر نکنید مگر اینکه روش تبدیل آن حسگر به شاخص مشترک مستند و تأیید شده باشد. اگر دستگاه چند سنسور دارد، ترکیب وزن‌دار آن‌ها باید بیرون از MEPO و با مستند فنی انجام شود.

`observed_at` باید ISO-8601 و دارای timezone باشد. تاریخ آینده مجاز نیست. شناسهٔ مشاهده در فایل یکتا باشد.

### `condition_policies_template.csv`

یک ردیف برای هر دارایی. آستانه‌ها و منحنی hazard ورودی تحلیلگر هستند:

- `warning_threshold`: شروع هشدار؛
- `maintenance_trigger_threshold`: آستانهٔ پیشنهاد نگهداری؛
- `critical_threshold`: وضعیت بحرانی؛
- `multiplier_at_critical`: ضریب خطر فرضی در وضعیت بحرانی؛
- `severity_exponent`: شکل منحنی بین آستانهٔ هشدار و بحرانی؛
- `max_observation_age_days`: حداکثر عمر مجاز آخرین مشاهده؛
- `trend_window_days`: بازهٔ محاسبهٔ روند.

رابطهٔ آستانه‌ها باید `warning < maintenance_trigger <= critical` باشد. مقدار multiplier یا exponent را برای رسیدن به تصمیم دلخواه انتخاب نکنید؛ منبع کالیبراسیون یا فرض سناریو را در `source_note` شرح دهید.

اگر مشاهده موجود نیست یا قدیمی‌تر از حد مجاز است، وضعیت `unknown` می‌شود. MEPO آن را سالم فرض نمی‌کند. به‌صورت پیش‌فرض اتصال گزارش به سناریوی نگهداری در چنین وضعی متوقف می‌شود. فقط با پذیرش صریح می‌توان نرخ پایه را نگه داشت.

`days_to_critical_threshold` یک برون‌یابی خطی از روند کوتاه‌مدت است و نباید به‌عنوان RUL تضمین‌شده یا زمان قطعی خرابی استفاده شود.

## ۲. قطعات یدکی

### `maintenance_part_requirements_template.csv`

برای هر کار نگهداری، قطعه، محل مصرف و تعداد موردنیاز را ثبت کنید. برای هر کلید task/part/location فقط یک ردیف بسازید و تعداد را جمع بزنید.

### `spare_part_inventory_template.csv`

موجودی آغاز افق، safety stock و هزینهٔ نگهداری هر واحد در روز را ثبت کنید. موجودی آغاز باید حداقل safety stock باشد. مقدار نامعلوم را صفر نگذارید.

### `spare_part_supplier_options_template.csv`

برای هر تأمین‌کننده × قطعه × محل یک گزینه ثبت کنید. lead time بر حسب روز کامل است. رسید سفارش در ابتدای روز ورود فرض می‌شود.

`unit_cost_toman` باید بهای تحویل‌شده در محل انبار باشد. اگر حمل داخل این قیمت است آن را دوباره در fixed cost وارد نکنید. ظرفیت روزانهٔ یک Supplier ID باید در همهٔ ردیف‌های او یکسان باشد؛ این ظرفیت میان همهٔ قطعات/مکان‌ها مشترک است.

اگر تأمین‌کننده برای یک قطعه در یک محل ندارید و موجودی فعلی کافی نیست، کار ممکن است infeasible شود؛ این رفتار درست است. مدل تأمین‌کننده یا lead time فرضی خلق نمی‌کند.

## ۳. چه کسی چه چیزی را تکمیل کند؟

**تیم عملیات/فنی:**
- مشاهدات واقعی وضعیت دستگاه، تاریخ، Asset ID و روش اندازه‌گیری؛
- موجودی شمارش‌شدهٔ قطعات به تفکیک محل؛
- مصرف واقعی قطعه در هر کار نگهداری؛
- پیشنهاد قیمت معتبر، lead time و سقف روزانهٔ تأمین‌کننده.

**تحلیلگر:**
- نرمال‌سازی شاخص condition و مستندکردن آستانه‌ها؛
- تعیین hazard multiplier از شواهد فنی یا سناریوی صریح؛
- ساخت `PreventiveMaintenanceScenario` از کارها و ظرفیت تیم‌ها؛
- اجرای مدل و بررسی infeasible/time_limit؛
- تطبیق هزینهٔ خرید و نگهداری قطعه با ledger مالی.

قالب‌های سناریو جایگزین ثبت روزانهٔ رویدادها نیستند.

## ۴. فرمان اجرا

```bash
python -m examples.economics.run_condition_assessment \
  --observations data/condition_observations.csv \
  --policies data/condition_policies.csv \
  --as-of 2026-12-22T12:00:00+03:30 \
  --provenance observed \
  --provenance-note "منبع، روش نرمال‌سازی و پنجرهٔ مشاهده را شرح دهید" \
  --output-dir outputs/condition \
  --maintenance-scenario-input outputs/preventive/maintenance_scenario.json \
  --maintenance-scenario-output outputs/condition/condition_adjusted_maintenance_scenario.json

python -m examples.economics.run_spare_aware_maintenance_planner \
  --maintenance-scenario outputs/condition/condition_adjusted_maintenance_scenario.json \
  --part-requirements data/maintenance_part_requirements.csv \
  --inventory data/spare_part_inventory.csv \
  --suppliers data/spare_part_supplier_options.csv \
  --provenance observed \
  --provenance-note "موجودی و پیشنهادهای تأمین در زمان cutoff تطبیق شده‌اند" \
  --output-dir outputs/spare_aware_maintenance
```

یا دمو مصنوعی کامل:

```bash
python -m examples.economics.run_condition_and_spares_demo
```

## ۵. محدودیت‌ها

- شاخص condition باید از قبل نرمال شده باشد؛ پردازش raw sensor وجود ندارد.
- مدل، hazard curve یا اثر علّی تعمیر را یاد نمی‌گیرد.
- روند خطی شاخص condition فقط diagnostic است، نه RUL معتبر.
- مصرف قطعات ناشی از خرابی تصادفی در مدل موجودی نیست؛ فقط مصرف کارهای زمان‌بندی‌شده وارد می‌شود.
- lead time قطعه قطعی و بر حسب روز کامل است.
- جابه‌جایی قطعه بین انبارها، تاریخ انقضا، جایگزین‌های مجاز، partial shipment و ریسک تأمین‌کننده مدل نشده‌اند.
- تابع هدف هزینهٔ کل سیستم را کمینه می‌کند؛ هنوز هزینهٔ قطعه را به پلتفرم/مالک تفکیک یا سود پلتفرم را بیشینه نمی‌کند.

موفقیت تست نرم‌افزار به‌معنای اعتبارسنجی دادهٔ واقعی یا سیاست نگهداری نیست.
