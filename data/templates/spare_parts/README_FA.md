# راهنمای قالب‌های Condition-Based و Spare Parts در MEPO 0.22

این فایل‌ها دادهٔ خام حسگر نیستند. `degradation_index` باید قبل از ورود به MEPO توسط تحلیلگر به شاخصی هم‌مقیاس تبدیل شده باشد: **۰ = وضعیت سالم، ۱ = وضعیت بحرانی**. ترکیب کانال‌های سنسور ناهمگون، کالیبراسیون دستگاه، و تبدیل دادهٔ خام به شاخص در این نسخه انجام نمی‌شود.

## condition_observations_template.csv

هر ردیف یک مشاهدهٔ وضعیت برای یک دارایی است. `observed_at` باید ISO-8601 و دارای timezone باشد. `measurement_basis` یکی از `sensor_composite`، `inspection_composite` یا `analyst_assessment` است. شناسه‌ها باید پایدار باشند و تاریخ مشاهده نباید بعد از زمان `as_of` باشد.

## condition_policies_template.csv

پارامترهای تحلیلگر برای هر Asset ID:

- `warning_threshold`: شروع هشدار؛
- `maintenance_trigger_threshold`: آستانهٔ پیشنهاد نگهداری؛
- `critical_threshold`: آستانهٔ وضعیت بحرانی؛
- `multiplier_at_critical` و `severity_exponent`: منحنی حساسیت فرضی برای تبدیل شاخص وضعیت به ضریب خطر خرابی؛
- `max_observation_age_days`: حداکثر تازگی قابل‌قبول مشاهده.

این منحنی باید با شواهد فنی یا کالیبراسیون مستند شود. MEPO اثر علّی تعمیر یا ضریب خطر را از روی یک یا دو مشاهده حدس نمی‌زند.

## maintenance_part_requirements_template.csv

قطعات لازم برای انجام هر کار نگهداری. برای یک ترکیب task/part/location فقط یک ردیف وارد کنید و مقدار را در `quantity_units` جمع بزنید.

## spare_part_inventory_template.csv

موجودی آغاز افق برای هر قطعه و محل. `safety_stock_units` نمی‌تواند از موجودی آغاز افق بیشتر باشد. موجودی و مصرف به‌صورت تعداد صحیح واحد قطعه ثبت می‌شوند.

## spare_part_supplier_options_template.csv

گزینهٔ تأمین قطعه، با lead time روز کامل. دریافت سفارش در ابتدای روز ورود فرض می‌شود. `supplier_daily_capacity_units` ظرفیت مشترک همان تأمین‌کننده در تمام گزینه‌های کالا/مکان اوست و باید در همهٔ ردیف‌های یک Supplier ID یکسان باشد.

هزینهٔ واحد را به‌صورت هزینهٔ تحویل‌شده تا مکان ثبت کنید؛ هزینهٔ حمل را دوباره در هزینهٔ ثابت اضافه نکنید. قیمت، lead time و ظرفیت باید از پیشنهاد معتبر یا فرض سناریویی مستند بیایند.

## اجرای تحلیل

ابتدا سناریوی نگهداری 0.21 را با ابزار موجود بسازید. سپس Condition assessment را اجرا کنید و با نرخ‌های تعدیل‌شده، سناریوی نگهداری را بسازید. در نهایت مدل مشترک نگهداری و قطعات را اجرا کنید.

```bash
python -m examples.economics.run_condition_assessment \
  --observations data/condition_observations.csv \
  --policies data/condition_policies.csv \
  --as-of 2026-12-22T12:00:00+03:30 \
  --provenance observed \
  --provenance-note "Source, normalization and observation window documented" \
  --output-dir outputs/condition

python -m examples.economics.run_spare_aware_maintenance_planner \
  --maintenance-scenario data/condition_adjusted_maintenance_scenario.json \
  --part-requirements data/maintenance_part_requirements.csv \
  --inventory data/spare_part_inventory.csv \
  --suppliers data/spare_part_supplier_options.csv \
  --provenance observed \
  --provenance-note "Inventory and supplier quotes reconciled at planning cutoff" \
  --output-dir outputs/spare_aware_maintenance
```

توجه: این نسخه موجودی قطعه را در همان محل نگه می‌دارد و جابه‌جایی قطعه بین انبارها، خرابی تصادفی و تقاضای قطعات ناشی از خرابی‌های ناگهانی را هنوز بهینه نمی‌کند.
