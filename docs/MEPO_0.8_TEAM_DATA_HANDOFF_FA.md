# راهنمای تیم برای MEPO 0.8 — عدم‌قطعیت احتمال سناریوها و سطح خدمت

## نکتهٔ اصلی

نسخهٔ ۰.۸ تصمیم خرید تجهیزات را در برابر عدم‌قطعیت خودِ احتمال سناریوها مقاوم‌تر می‌کند. در نسخهٔ ۰.۷ برای هر سناریو یک احتمال اسمی داشتیم؛ حالا تحلیلگر می‌تواند علاوه بر احتمال اسمی، کران پایین و بالای احتمال را هم مستند کند.

**این تغییر به معنی درخواست دادهٔ خام بیشتر از تیم عملیات نیست.** تیم همچنان رویدادهای واقعی را ثبت می‌کند. ساخت سناریو و تعیین بازهٔ احتمال، کار تحلیلگر است.

## داده‌های واقعی که باید از عملیات دریافت شوند

اولویت جمع‌آوری همان است:

1. `demand_requests`: هر نیاز واقعی مشتری، چه موفق و چه ناموفق.
2. `rental_episodes`: هر اجارهٔ تحویل‌شده، شامل اجاره‌های جاری با زمان مشاهده.
3. `asset_registry`: هر دستگاه فیزیکی و کانال مالکیت آن.
4. `financial_transactions`: حرکت وجه، تسویه و ثبت حسابداری با نقش مشخص.
5. `cost_events`: رویدادهای هزینه با شناسه و ارجاع به تراکنش در صورت وجود.
6. `supplier_contracts`: نسخهٔ قرارداد هر مالک × دستهٔ تجهیز.
7. `segment_month_coverage`: پوشش واقعی استخراج تقاضا برای هر ماه × دسته × منطقه.
8. `listing_exposures`: فقط Listingهایی که واقعاً در یک لحظه به مشتری نمایش داده شده‌اند.
9. `supplier_offer_events`: تمام پیشنهادهای واقعاً ارسال‌شده به مالکان، نه فقط موارد پذیرفته یا تحویل‌شده.

برای این داده‌ها همان راهنماهای ۰.۴، ۰.۵ و ۰.۶ را دنبال کنید.

## تفاوت قالب‌های `sourcing_*` با فرم عملیاتی

فایل‌های زیر خروجی آماده‌سازی تحلیلگر هستند؛ آن‌ها را برای پرکردن روزمره به تیم عملیات ندهید:

- `sourcing_segments_template.csv`
- `sourcing_owned_maintenance_template.csv`
- `sourcing_uncertainty_states_template.csv`
- `sourcing_third_party_capacity_template.csv`
- `sourcing_demand_cohorts_template.csv`
- `sourcing_scenario_metadata_template.json`

تحلیلگر این فایل‌ها را بعد از پاک‌سازی داده‌های واقعی، برآورد تقاضا، تفکیک کانال انتخاب مشتری و برآورد قابلیت تأمین مالکان آماده می‌کند.

## دو ستون جدید در جدول سناریوها

در `sourcing_uncertainty_states_template.csv`:

- `probability`: احتمال اسمی سناریو؛ جمع تمام احتمال‌های اسمی باید ۱ باشد.
- `probability_lower_bound`: کران پایین احتمال سناریو.
- `probability_upper_bound`: کران بالای احتمال سناریو.

کران پایین و بالا باید هر دو پر شوند یا هر دو خالی بمانند. اگر خالی باشند، MEPO آن سناریو را با احتمال اسمی قطعی در نظر می‌گیرد.

**این کران‌ها فاصلهٔ اطمینان آماری نیستند، مگر اینکه تحلیلگر روش آماری و شواهد لازم را مستند کرده باشد.** آن‌ها محدودهٔ عدم‌قطعیت احتمال‌اند. مثلاً نباید صرفاً چون احتمال یک سناریو ۲۰٪ است، بدون دلیل کران‌های ۱۰٪ و ۳۰٪ تعیین شود.

## محدودیت سطح خدمت در نسخهٔ ۰.۸

در `sourcing_scenario_metadata_template.json` دو پارامتر اختیاری اضافه شده‌اند:

- `minimum_system_fulfilment_rate`: حداقل سهم کل تقاضای همان سناریو که باید خدمت بگیرد.
- `chance_constraint_epsilon`: بیشترین احتمال قابل‌قبول برای شکست این حداقل.

این دو پارامتر باید با هم تنظیم شوند. برای مثال، `minimum_system_fulfilment_rate = 0.90` و `chance_constraint_epsilon = 0.05` یعنی مدل باید با تضمین محافظه‌کارانه احتمال سناریوها، حداقل ۹۰٪ تقاضا را در دست‌کم ۹۵٪ احتمال تضمین کند.

در پیاده‌سازی فعلی، کران بالای احتمال سناریوهای شکست با هم جمع می‌شود. این یک کران محافظه‌کارانه و معتبر است، ولی ممکن است از احتمال شکست واقعی در بدترین توزیع بزرگ‌تر باشد و بعضی جواب‌های شدنی را رد کند.

## مقایسهٔ سه سیاست

گزارش ۰.۸ سه سیاست را نشان می‌دهد:

1. سیاست مرجع تک‌سناریویی: خرید فقط براساس سناریوی مرجع انتخاب‌شده؛ سپس ارزیابی همان خرید در کل سناریوها.
2. سیاست stochastic: بهینه‌سازی با احتمال‌های اسمی.
3. سیاست robust: بهینه‌سازی با بازهٔ احتمال‌های مجاز.

سناریوی مرجع پیش‌فرض، سناریویی است که بالاترین احتمال اسمی را دارد؛ تحلیلگر می‌تواند شناسهٔ سناریوی دیگری را نیز مشخص کند. سیاست مرجع، میانگین‌گیری از داده‌ها نیست.

## اجرای مدل

ساخت JSON استاندارد از CSVها:

```bash
python -m examples.portfolio.assemble_sourcing_scenario \
  --metadata data/templates/sourcing_scenario_metadata_template.json \
  --segments data/templates/sourcing_segments_template.csv \
  --maintenance data/templates/sourcing_owned_maintenance_template.csv \
  --states data/templates/sourcing_uncertainty_states_template.csv \
  --capacity data/templates/sourcing_third_party_capacity_template.csv \
  --demand data/templates/sourcing_demand_cohorts_template.csv \
  --output experiments/real_data/processed/integrated_sourcing_scenario.json
```

اجرای مدل و مقایسهٔ stochastic با robust:

```bash
python -m examples.portfolio.run_integrated_sourcing \
  --input experiments/real_data/processed/integrated_sourcing_scenario.json \
  --output-dir experiments/results/your_run \
  --compare-nominal
```

برای استفاده از شناسهٔ مرجع خاص، تابع `compare_nominal_and_robust_sourcing` در کد پایتون پارامتر `reference_state_id` می‌گیرد.

## هشدارهای تحلیلی

- probability bounds را حدس نزنید؛ روش کالیبراسیون را ثبت کنید.
- احتمال‌ها و ظرفیت‌های مشترک تقاضا/تأمین باید همبستگی‌های واقعی را حفظ کنند.
- CVaR در نسخهٔ ۰.۸ هنوز با احتمال اسمی محاسبه می‌شود، نه بدترین احتمال مجاز.
- قید chance constraint از جمع کران بالای احتمال سناریوهای شکست استفاده می‌کند و محافظه‌کارانه است.
- همهٔ خروجی‌های دمو مصنوعی‌اند و توصیهٔ خرید یا برآورد بازار محسوب نمی‌شوند.
- اطلاعات هویتی مشتری/مالک، شماره تماس، نشانی دقیق و اطلاعات بالینی وارد دادهٔ پژوهشی نشود.
