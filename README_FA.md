# MEPO — بستهٔ داده و راهنمای نسخهٔ ۰.۱۲

این بسته شامل قالب‌های داده و JSON Schemaهای فعلی MEPO است.

## اولویت جمع‌آوری داده

داده‌های پایهٔ تقاضا، اجاره، دارایی، تراکنش و هزینه و قرارداد مالکان را طبق راهنمای نسخهٔ ۰.۴ جمع‌آوری کنید. سپس اگر سوابق واقعی آن‌ها وجود دارد، رویدادهای نمایش Listing، پاسخ مالک، پوشش ساعتی تقاضا و انتقال فیزیکی تجهیز را اضافه کنید.

## انتقال واقعی در برابر سناریوی انتقال

- `data/templates/estimation/asset_transfer_events_template.csv` برای رویدادهای واقعی ثبت‌شدهٔ انتقال است.
- `data/templates/simulation/transfer_lanes_template.csv` مسیر و مفروضات سناریو را برای شبیه‌ساز تعریف می‌کند.
- `data/templates/simulation/asset_initial_locations_template.csv` محل فیزیکی شروع دارایی را در سناریو مشخص می‌کند.
- `data/templates/simulation/scheduled_asset_transfers_template.csv` برنامهٔ فرضی انتقال یک Asset ID مشخص را تعریف می‌کند.
- `data/templates/rebalancing/geographic_rebalancing_scenario_template.json` ورودی تحلیلگر به مدل MILP جابه‌جایی موجودی است؛ هر اجرا فقط یک دستهٔ تجهیز را مدل می‌کند.

قالب‌های سناریو فرم ثبت روزانهٔ تیم عملیات نیستند. آن‌ها باید توسط تحلیلگر از روی سوابق و مفروضات مستند ساخته شوند.

## حریم خصوصی

نام، شماره تماس، شناسه ملی، اطلاعات درمانی، نشانی دقیق مشتری و اطلاعات بانکی را وارد بستهٔ پژوهشی نکنید. شناسه‌های مستعار پایدار برای دارایی، مالک، خودرو، ارائه‌دهنده و منطقه استفاده کنید.

مقدار نامعلوم را خالی بگذارید و در metadata/یادداشت تحویل توضیح دهید. صفر فقط وقتی ثبت شود که منبع واقعاً صفر را تأیید کرده باشد.

## مرجع

- `docs/MEPO_0.4_DATA_COLLECTION_SPEC.md`
- `docs/MEPO_0.12_GEOGRAPHIC_REBALANCING.md`
- `docs/MEPO_0.12_TEAM_DATA_HANDOFF_FA.md`
- `docs/MEPO_0.12_DATA_PACK_INDEX_FA.md`
