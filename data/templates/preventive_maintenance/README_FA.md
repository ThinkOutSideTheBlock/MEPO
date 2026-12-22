# قالب‌های برنامه‌ریزی نگهداری پیشگیرانه — MEPO 0.21

این پوشه ورودی تحلیلگر برای برنامه‌ریز نگهداری نسخهٔ ۰.۲۱ را دارد. این فایل‌ها فرم اجباری روزانهٔ تیم عملیات نیستند.

## فایل‌ها

- `maintenance_planning_metadata_template.json`: افق برنامه، نرخ تنزیل، منشأ داده و یادداشت شواهد.
- `maintenance_tasks_template.csv`: یک ردیف برای هر دارایی و یک کار نگهداری در افق برنامه.
- `maintenance_teams_template.csv`: مهارت‌ها و ساعت ظرفیت روزانهٔ تیم‌های نگهداری. مقادیر آرایه‌ای باید JSON معتبر باشند؛ مثال: `[4,4,0]`.
- `scheduled_preventive_maintenance_template.csv`: خروجی زمان‌بندی برای اتصال به شبیه‌ساز؛ آن را دستی با حدس پر نکنید.

## معنای مهم فیلدها

- `failure_rate_per_1000_operating_hours`: از خروجی تخمین‌گر قابلیت اتکای ۰.۱۹ یا یک فرض مستند می‌آید.
- `post_maintenance_failure_rate_multiplier`: خروجی تخمین‌گر ۰.۱۹ نیست؛ اثربخشی پس از سرویس باید شواهد معتبر یا فرض تحلیلگر باشد. مقدار ۰.2 یعنی نرخ پس از سرویس ۲۰٪ نرخ پیش از سرویس فرض شده است.
- `duration_hours`: در این نسخه هم ساعت اشغال دارایی و هم ساعت مصرف ظرفیت تیم است. اگر این دو در عملیات تفاوت دارند، فعلاً باید این ساده‌سازی را در یادداشت تحلیل ثبت کنید.
- `operating_hours_per_day`: exposure عملیاتی مفروض برای دارایی، نه الزاماً ۲۴ ساعت.
- `downtime_opportunity_cost_per_hour_toman`: هزینهٔ فرصت صریح؛ مراقب دوباره‌شماری زیان تقاضای ازدست‌رفته با هزینه‌های دیگر باشید.
- `maintenance_cost_toman`: هزینهٔ مستقیم سرویس، شامل نیروی کار و قطعات بر اساس تعریف حسابداری سناریو.
- `cost_bearer`: فقط `platform` یا `owner`. هزینهٔ مالک مستقل نباید به‌طور خودکار به پلتفرم منتسب شود.

## اجرای مدل

```bash
python -m examples.economics.assemble_preventive_maintenance_scenario \
  --metadata data/templates/preventive_maintenance/maintenance_planning_metadata_template.json \
  --tasks /path/to/maintenance_tasks.csv \
  --teams /path/to/maintenance_teams.csv \
  --output /path/to/preventive_maintenance_scenario.json

python -m examples.economics.run_preventive_maintenance_planner \
  --input /path/to/preventive_maintenance_scenario.json \
  --output-dir outputs/preventive_maintenance
```

برای تزریق برنامه به پیکربندی شبیه‌سازی، `scheduled_preventive_maintenance.json` یا CSV خروجی را به assembler شبیه‌سازی بدهید: `--scheduled-preventive-maintenance`. پنجره‌ای که هنگام شروع دارایی را مشغول یا در حال انتقال ببیند، به‌عنوان missed گزارش می‌شود؛ شبیه‌ساز آن را خودکار به زمان دیگری منتقل نمی‌کند.

**مقادیر نامعلوم را حدس نزنید.** در صورت نبود نرخ خرابی، هزینه، زمان تعمیر یا اثربخشی پس از سرویس، آن را با فرض مشخص و برچسب‌خورده وارد کنید یا تحلیل را متوقف کنید. دادهٔ مصنوعی یا فرض تحلیلگر نباید به‌عنوان دادهٔ واقعی معرفی شود.
