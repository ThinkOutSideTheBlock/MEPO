# MEPO 0.14 — فهرست بستهٔ داده

این بسته شامل همهٔ قالب‌های دادهٔ نسخه‌های قبلی و قالب‌های تحلیلگرِ مدل یکپارچهٔ ۰.۱۴ است.

## قالب‌های جدید ۰.۱۴

- `integrated_assets_template.csv`
- `zones_template.csv`
- `lanes_template.csv`
- `period_demand_template.csv`
- `vehicle_fleet_template.csv`
- `directed_travel_matrix_template.csv`
- `owner_transfer_capacity_template.csv`
- `scenario_metadata_template.json`

راهنمای این قالب‌ها: `data/templates/integrated_operations/README_FA.md`.

## قالب‌های تاریخی و پایه

پوشه‌های `estimation/`, `portfolio/`, `rebalancing/`, `simulation/`, `sourcing/` و `vehicle_routing/` نیز برای حفظ تداوم قراردادهای قبلی در بسته نگه داشته شده‌اند.

## نکتهٔ کاربردی

قالب‌های integrated operations برای تحلیلگر سناریو هستند؛ نه فرم ثبت روزانهٔ تیم عملیات. تیم عملیات باید رخداد واقعی تقاضا، اجاره، دارایی، پیشنهاد مالک، انتقال و هزینه را ثبت کند. تحلیلگر بعداً سناریوی چنددوره‌ای را از دادهٔ معتبر می‌سازد.

## حریم خصوصی

اطلاعات هویتی مشتری، مالک، حساب بانکی، نشانی دقیق و اطلاعات درمانی را وارد بسته نکنید. از شناسه‌های مستعار پایدار و مناطق تجمیعی استفاده کنید.


## شمار فایل‌ها در بستهٔ ۰.۱۴

- ۴۶ قالب CSV
- ۷ قالب JSON
- ۸۷ JSON Schema در کل مخزن (شامل ۱۲ Schema جدید integrated operations)
- راهنماها و مشخصات نسخه‌های ۰.۴، ۰.۱۱ تا ۰.۱۴
