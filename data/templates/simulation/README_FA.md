# قالب‌های پیکربندی شبیه‌سازی MEPO 0.9

این فایل‌ها **فرم ثبت رویداد خام برای تیم عملیات نیستند**. این‌ها ورودی تحلیلی هستند که تحلیلگر پس از آماده‌سازی داده‌های مجاز و کالیبره‌کردن مدل از آن‌ها استفاده می‌کند.

| فایل | یک ردیف نشان‌دهندهٔ چیست؟ | منبع/روش پیشنهادی |
|---|---|---|
| `segment_process_template.csv` | یک فرآیند ورود تقاضا برای دسته/منطقه | نرخ تقاضا از 0.4؛ مدت اجاره و احتمال تمدید از دادهٔ مدت و تمدید |
| `listing_choices_template.csv` | احتمال انتخاب هر Listing در یک بخش | برآورد 0.5 و احتمال گزینهٔ عدم خرید |
| `listings_template.csv` | مشخصات اقتصادی و ظرفیت یک Listing ثابت | دارایی، قیمت، هزینه، کانال و ظرفیت معتبر |
| `supplier_reliability_template.csv` | سیاست رفتاری تخمینی یک مالک مستقل | پاسخ، پذیرش و تحویل از 0.6 |
| `simulation_metadata_template.json` | فرادادهٔ سناریو و مفروضات اجرا | تحلیلگر باید روش کالیبراسیون را مستند کند |

## قواعد حیاتی

1. `no_purchase_probability + sum(choice_probability) = 1` برای هر دسته/منطقه.
2. فقط Listingهایی را وارد کنید که در معرض انتخاب مشتری قرار می‌گیرند؛ گزینهٔ دیده‌نشده را اختراع نکنید.
3. ظرفیت هر Listing باید با دارایی‌های فیزیکی یکتا reconcile شود. نسخهٔ 0.9 هنوز یک Asset را در چند Listing deduplicate نمی‌کند.
4. نرخ پاسخ، پذیرش و تحویل مالک را یکی نگیرید. هرکدام پارامتر جداست.
5. توزیع lognormal مدت اجاره صرفاً انتخاب توزیعی مدل است؛ میانگین KM به‌تنهایی CV را تعیین نمی‌کند. برای CV و شکل توزیع، تحلیل جداگانه و آزمون برازش لازم است.
6. از PII مشتری، نشانی دقیق، اطلاعات سلامت یا شناسهٔ مالک استفاده نکنید.
7. برای policy comparison تمام سیاست‌ها باید نرخ ورود و شناسهٔ segment یکسان داشته باشند تا ورودی‌های تصادفی مشترک معتبر بمانند.
8. خروجی شبیه‌سازی پیش‌بینی قطعی نیست؛ میانگین، صدک‌ها و پراکندگی تکرارها را کنار هم گزارش کنید.

## تبدیل قالب‌ها به ورودی استاندارد و اجرا

پس از تکمیل فایل‌های پیکربندی توسط تحلیلگر، آن‌ها را با assembler به JSON استاندارد تبدیل کنید:

```bash
python -m examples.simulation.assemble_simulation_config \
  --metadata /path/to/simulation_metadata.json \
  --segments /path/to/segment_process.csv \
  --choices /path/to/listing_choices.csv \
  --listings /path/to/listings.csv \
  --suppliers /path/to/supplier_reliability.csv \
  --output /path/to/event_simulation_config.json
```

سپس اجرا:

```bash
python -m examples.simulation.run_simulation \
  --input /path/to/event_simulation_config.json \
  --output-dir /path/to/simulation-results \
  --replications 500
```

برای تولید event log، فقط یک تکرار اجرا کنید:

```bash
python -m examples.simulation.run_simulation \
  --input /path/to/event_simulation_config.json \
  --output-dir /path/to/one-replication-trace \
  --replications 1 --capture-event-log
```

داده‌های واقعی خام را در Git commit نکنید. سناریوی آماده‌شده باید de-identified باشد و provenance، تاریخچهٔ آموزش/آزمون و نسخهٔ پارامترهای تخمین را همراه داشته باشد.
