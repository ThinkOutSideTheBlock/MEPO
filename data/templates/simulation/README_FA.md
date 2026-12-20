# قالب‌های پیکربندی شبیه‌سازی MEPO 0.11

این فایل‌ها **فرم ثبت رویداد خام برای تیم عملیات نیستند**. این‌ها ورودی تحلیلی هستند که تحلیلگر پس از آماده‌سازی داده‌های مجاز و کالیبره‌کردن مدل از آن‌ها استفاده می‌کند.

| فایل | یک ردیف نشان‌دهندهٔ چیست؟ | منبع/روش پیشنهادی |
|---|---|---|
| `segment_process_template.csv` | یک فرآیند ورود تقاضا برای دسته/منطقه | نرخ از تقاضای ۰.۴؛ ضرایب ساعتی/هفتگی از زمان ثبت درخواست‌ها با پوشش کافی |
| `listing_choices_template.csv` | احتمال انتخاب هر Listing در یک بخش | برآورد ۰.۵ و احتمال گزینهٔ عدم خرید |
| `listings_template.csv` | مشخصات اقتصادی و ظرفیت یک Listing ثابت | ظرفیت فیزیکی، شناسهٔ دارایی، کانال و هزینه‌ها |
| `supplier_reliability_template.csv` | سیاست رفتاری تخمینی یک مالک مستقل | پاسخ، پذیرش و تحویل از ۰.۶؛ سقف ظرفیت مشترک مالک از موجودی واقعی |
| `simulation_metadata_template.json` | فرادادهٔ سناریو و مفروضات اجرا | تحلیلگر باید روش کالیبراسیون را مستند کند |

## قواعد حیاتی

1. `no_purchase_probability + sum(choice_probability) = 1` برای هر دسته/منطقه.
2. فقط Listingهایی را وارد کنید که در معرض انتخاب مشتری قرار می‌گیرند؛ گزینهٔ دیده‌نشده را اختراع نکنید.
3. `hourly_arrival_multipliers_json` باید آرایهٔ JSON شامل دقیقاً ۲۴ عدد نامنفی با میانگین حسابی ۱ باشد. ترتیب از ساعت ۰۰ تا ۲۳ است.
4. `weekday_arrival_multipliers_json` باید آرایهٔ JSON شامل دقیقاً ۷ عدد نامنفی با میانگین ۱ باشد. ترتیب دوشنبه تا یکشنبه است. `start_weekday_index`: دوشنبه=۰ تا یکشنبه=۶؛ باید برای تمام segmentها یکسان باشد.
5. ضرایب زمانی نرخ روزانهٔ پایه را تغییر نمی‌دهند؛ فقط توزیع ورود را در طول روز/هفته جابه‌جا می‌کنند. فرآیند در هر بازهٔ یک‌ساعته Poisson با شدت ثابت دارد و زمان ورود درون آن بازه یکنواخت است. خوشه‌بندی کوتاه‌مدت و همبستگی زمانی مدل نمی‌شود.
6. `physical_asset_ids_json` یک آرایه JSON از شناسه‌های پایدار دارایی‌های فیزیکی همان Listing است. تعداد شناسه‌ها باید برابر `capacity_units` باشد. اگر دو Listing از یک دستگاه استفاده می‌کنند، عین همان `asset_id` را در هر دو ثبت کنید؛ شناسهٔ تکراری فقط در Listingهای دارای کانال، مالک و segment یکسان مجاز است.
7. برای دارایی‌های قدیمی می‌توان `physical_asset_ids_json` را خالی گذاشت؛ در این صورت شناسه‌های مصنوعی مجزا و مختص هر Listing ساخته می‌شوند. در این حالت deduplication بین Listingها انجام نمی‌شود. شناسهٔ مصنوعی با پیشوند رزروشدهٔ `__mepo_synthetic_asset__:` ساخته می‌شود؛ از این پیشوند برای شناسهٔ واقعی استفاده نکنید. خروجی مدل منشأ شناسه را با `provided` یا `synthetic_listing_scoped` مشخص می‌کند.
8. `shared_capacity_units` در فایل مالک، سقف تعداد واحدهای هم‌زمانی است که مالک می‌تواند در تمام Listingهای شخص ثالث خود تعهد کند. خالی یعنی تعداد دارایی‌های فیزیکی یکتای ثبت‌شده برای همان مالک. مقدار آن نمی‌تواند از تعداد دارایی‌های یکتا بیشتر باشد.
9. کمبود ظرفیت دارایی با کمبود سقف مشترک مالک متفاوت است و جداگانه گزارش می‌شود. هیچ‌کدام باعث انتقال تقاضای انتخاب‌شده به Listing دیگر نمی‌شوند.
10. نرخ پاسخ، پذیرش و تحویل مالک را یکی نگیرید. اگر Listing منحنی `rental_duration_km_curve_json` دریافت کند، منحنی باید از کالیبراسیون ۰.۱۱ با منبع و گروه دسته/منطقه/کانال سازگار آمده باشد؛ `duration_profile_source_note` را خالی نگذارید. در این Segment، `extension_probability` باید صفر باشد چون تمدیدهای واقعی در مدت اجاره مشاهده‌شده وجود دارند. اگر منحنی KM ندهید، پارامتر lognormal همچنان fallback است.
11. PII مشتری، نشانی دقیق، اطلاعات سلامت یا شناسهٔ مستقیم مالک را وارد نکنید.
12. برای policy comparison تمام سیاست‌ها باید نرخ پایه، پروفایل ساعتی/هفتگی و روز شروع تقویم یکسان داشته باشند تا ورودی‌های تصادفی مشترک معتبر بمانند.
13. خروجی شبیه‌سازی پیش‌بینی قطعی نیست؛ میانگین، صدک‌ها و پراکندگی تکرارها را کنار هم گزارش کنید.

## تبدیل قالب‌ها به ورودی استاندارد و اجرا

پس از تکمیل فایل‌های پیکربندی توسط تحلیلگر:

```bash
python -m examples.simulation.assemble_simulation_config \
  --metadata /path/to/simulation_metadata.json \
  --segments /path/to/segment_process.csv \
  --choices /path/to/listing_choices.csv \
  --listings /path/to/listings.csv \
  --suppliers /path/to/supplier_reliability.csv \
  --output /path/to/event_simulation_config.json
```

سپس:

```bash
python -m examples.simulation.run_simulation \
  --input /path/to/event_simulation_config.json \
  --output-dir /path/to/simulation-results \
  --replications 500
```

خروجی شامل `per_asset_aggregates.csv` و `temporal_arrival_profiles.csv` نیز خواهد بود. برای event log فقط یک تکرار اجرا کنید. داده‌های واقعی خام را در Git commit نکنید؛ شناسه‌های دارایی و مالک باید پایدار اما غیرمستقیم باشند.


## کالیبراسیون تاریخی ۰.۱۱

برای کالیبراسیون زمانی از جدول جداگانهٔ `temporal_hourly_coverage_template.csv` در پوشهٔ estimation استفاده کنید. این فایل را تحلیلگر از روی لاگ‌های سامانه و ساعات پوشش منبع می‌سازد؛ فرم روزانهٔ تیم عملیات نیست. نحوهٔ ثبت پوشش، منطقهٔ زمانی IANA، روزهای ناقص و ساعت تکراری DST در `data/templates/estimation/README_TEMPORAL_COVERAGE_FA.md` توضیح داده شده است.

کالیبراسیون با درخواست‌ها، پوشش ساعتی و اجاره‌های واقعی:

```bash
python -m examples.simulation.calibrate_from_history \
  --requests /path/to/demand_requests.csv \
  --temporal-coverage /path/to/temporal_hourly_coverage.csv \
  --rentals /path/to/rental_episodes.csv \
  --data-provenance observed \
  --provenance-note "Source window, timezone, coverage and censoring documented" \
  --output-bundle /path/to/simulation_calibration_bundle.json
```

برای اعمال به config از `--config-input` و `--config-output` استفاده کنید. پروفایل زمانیِ همگرا‌نشده پیش‌فرض رد می‌شود؛ پذیرش موقت آن نیازمند گزینهٔ صریح `--allow-nonconverged-temporal` است و در provenance پیکربندی ثبت می‌شود. در KM، جرم بقای باقی‌مانده پس از آخرین زمان مشاهده‌شده برون‌یابی نمی‌شود و دارایی تا پایان افق شبیه‌سازی اشغال می‌ماند. نسخهٔ ۰.۱۱ تغییر ساعت تابستانی را در موتور اجرا نمی‌کند و انتقال دارایی بین مناطق را مدل نمی‌کند.
