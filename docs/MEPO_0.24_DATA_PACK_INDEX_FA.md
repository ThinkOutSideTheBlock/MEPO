# فهرست بستهٔ دادهٔ MEPO 0.24

- `data/templates/multistage_spares/multistage_spare_planning_scenario_template.json`: قالب اصلی اجرایی مدل درخت سناریو.
- `information_nodes_template.csv`: ساختار گره‌ها و احتمال‌های شرطی.
- `node_corrective_demands_template.csv`: تقاضای اصلاحی آشکارشده در هر گره.
- `node_supplier_delivery_shocks_template.csv`: شوک تحویل آشکارشده در روز رسید اسمی.
- `open_purchase_orders_template.csv`: سفارش‌های بازِ واردشده از افق قبلی برای replan بدون دوباره‌سفارش‌دادن.
- `data/synthetic/multistage_spares/multistage_spare_tree_scenario.json`: سناریوی مصنوعی کامل برای تست.
- `schemas/economics/multistage_*.schema.json`: قرارداد JSON ورودی و خروجی مدل.
- `docs/MEPO_0.24_MULTISTAGE_STOCHASTIC_SPARES.md`: مشخصات فنی و ریاضی.
- `docs/MEPO_0.24_TEAM_DATA_HANDOFF_FA.md`: راهنمای تیم و تحلیلگر.
- `outputs/0.24/multistage_spares_demo/`: نتیجهٔ دمو، سیاست سفارش در سطح node، موجودی و هزینهٔ برگ‌ها.

CSVها برای آماده‌سازی و ممیزی دستی هستند؛ اجرای CLI در این نسخه ورودی JSON کامل را می‌خواند. هنوز CSV assembler خودکار برای این سه فایل ارائه نشده است.
