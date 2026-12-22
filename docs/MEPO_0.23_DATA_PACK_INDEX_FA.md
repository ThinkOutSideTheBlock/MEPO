# فهرست بستهٔ داده MEPO 0.23

## قالب‌های جدید

| فایل | کاربرد | مسئول تهیه |
|---|---|---|
| `uncertainty_scenarios_template.csv` | سناریو و احتمال سناریو | تحلیلگر |
| `corrective_spare_demands_template.csv` | تقاضای اصلاحی قطعات در هر سناریو | تحلیلگر از سوابق و مفروضات مستند |
| `supplier_delivery_shocks_template.csv` | تحویل به‌موقع، تأخیر یا شکست سفارش عادی | تحلیلگر از تاریخچهٔ تأمین/سناریو |
| `emergency_spare_supplier_options_template.csv` | قیمت و Lead Time تأمین فوری | خرید/تحلیلگر |
| `stochastic_spare_planning_scenario_template.json` | ورودی نهایی مدل دو‌مرحله‌ای | تحلیلگر |

## قالب‌های استفاده‌شدهٔ مجدد از 0.22

- `spare_part_inventory_template.csv`
- `spare_part_supplier_options_template.csv`
- `maintenance_part_requirements_template.csv`
- برنامهٔ ثابت نگهداری `PreventiveMaintenancePlan` که از خروجی 0.21/0.22 می‌آید.

قالب‌های جدید سناریویی و تحلیلگری‌اند؛ به اپراتور ندهید تا بر اساس حدس روزانه پر کند. شواهد واقعی باید از سوابق سفارش، رسید انبار، زمان تأمین و درخواست تعمیر استخراج شوند.

## شمار فایل‌های بسته

نسخهٔ فعلی کاتالوگ شامل ۶۱ قالب CSV، دوازده قالب JSON و ۱۳۴ JSON Schema است. بستهٔ نهایی علاوه بر آن‌ها مستندات نسخه‌ها و ورودی/خروجی دموهای برچسب‌خوردهٔ مصنوعی را نگه می‌دارد. بعد از ساخت بسته، `MANIFEST.sha256` جداگانه برای تمام فایل‌های بسته تولید می‌شود.
