# فهرست بستهٔ دادهٔ MEPO 0.12

بسته شامل ۳۴ قالب CSV، پنج قالب JSON و ۶۸ JSON Schema فعلی مخزن است تا تیم و تحلیلگر نسخهٔ واحدی از قراردادها داشته باشند.

## دسته‌بندی قالب‌ها

- **Estimation:** دادهٔ پایهٔ تقاضا، اجاره، دارایی، قرارداد، رویداد هزینه/مالی، Listing exposure، تأمین‌کننده، پوشش زمانی، لجستیک و رویداد انتقال تاریخی.
- **Simulation:** پروفایل تقاضا، Listingها، عرضه‌کنندگان، خطوط انتقال، محل اولیهٔ دارایی چندمنطقه‌ای و انتقال برنامه‌ریزی‌شده.
- **Rebalancing:** سناریوی تجمیعی تک‌دسته‌ای برای MILP جابه‌جایی منطقه‌ای.
- **Portfolio / sourcing:** قالب‌های نسخه‌های قبلی برای اقتصاد چرخهٔ عمر دارایی و تأمین چندسناریویی حفظ شده‌اند.

## خلاصه‌سازی تاریخی مسیر انتقال

پس از استخراج و اعتبارسنجی `asset_transfer_events.csv`، دستور `python -m examples.estimation.calibrate_transfer_lanes` آمار توصیفی زمان سفر، مسافت و هزینه را برای هر دسته و مسیر جهت‌دار تولید می‌کند. خروجی هش ورودی و تعداد نمونهٔ هر معیار را دارد؛ lane را خودکار ایجاد یا تأیید نمی‌کند.

## تفاوت «تاریخچه» و «سناریو»

`asset_transfer_events_template.csv` برای رویداد انتقالی است که واقعاً ثبت شده است. در مقابل، `transfer_lanes_template.csv` و `scheduled_asset_transfers_template.csv` برای ساخت فرض‌ها و برنامهٔ یک آزمایش شبیه‌سازی‌اند. `geographic_rebalancing_scenario_template.json` نیز ورودی تحلیلگر به optimizer است، نه فرم ثبت روزانهٔ تیم عملیات.

## حریم خصوصی

هیچ نام/شماره تلفن مشتری، نشانی دقیق، دادهٔ درمانی یا شناسهٔ حساب بانکی نباید وارد بستهٔ پژوهشی شود. از شناسه‌های مستعار پایدار برای asset، owner، vehicle، provider و zone استفاده کنید.

## اجرای نمونه‌ها

- ساخت و اجرای MILP: `examples/operations/build_toy_geographic_rebalancing.py` و `examples/operations/run_geographic_rebalancing.py`.
- شبیه‌سازی انتقال یک دستگاه فیزیکی: `examples/simulation/build_geographic_transfer_demo.py` و `examples.simulation.run_simulation`.

تمام داده‌های نمونه مصنوعی هستند و برای تست نرم‌افزار ساخته شده‌اند، نه برای تخمین بازار یا توصیهٔ عملیاتی.
