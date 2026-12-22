# فهرست بستهٔ داده MEPO 0.22

## قالب‌های جدید condition-based

- `data/templates/condition_based/condition_observations_template.csv`
- `data/templates/condition_based/condition_policies_template.csv`
- `data/templates/condition_based/condition_metadata_template.json`

## قالب‌های جدید قطعات یدکی

- `data/templates/spare_parts/maintenance_part_requirements_template.csv`
- `data/templates/spare_parts/spare_part_inventory_template.csv`
- `data/templates/spare_parts/spare_part_supplier_options_template.csv`
- `data/templates/spare_parts/README_FA.md`

## JSON Schemaهای جدید

۱۱ فایل در `schemas/economics/` با پیشوندهای `asset_condition_` و `spare_` و `maintenance_part_requirement.schema.json`.

## CLIها

- `examples/economics/run_condition_assessment.py`
- `examples/economics/run_spare_aware_maintenance_planner.py`
- `examples/economics/run_condition_and_spares_demo.py`
- `examples/simulation/build_condition_adjusted_reliability.py` — اتصال خروجی تعدیل‌شدهٔ ۰.۱۹ به سازندهٔ policyهای خرابی شبیه‌ساز.

## خروجی مصنوعی

`outputs/0.22/condition_spares/` شامل condition assessment، سناریوی تعدیل‌شده، برنامهٔ خرید قطعه، موجودی روزانه و گزارش برنامه‌ریزی است. این داده‌ها فقط برای تست نرم‌افزارند.
