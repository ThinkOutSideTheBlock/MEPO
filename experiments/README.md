# Experiment workspace

Each experiment should have a unique `run_id` and preserve its input scenario, config, input hashes, model commit, solver/version, seed, output schema, validation checks and interpretation.

- `real_data/raw/`: local-only, immutable source data; ignored by Git.
- `real_data/processed/`: local-only de-identified/reconciled data; ignored by Git.
- `synthetic/baseline/`: synthetic reference datasets.
- `synthetic/stress/`: adversarial and stress-test datasets.
- `results/<run_id>/`: run-specific artifacts. Commit only non-sensitive, appropriately sized reproducibility artifacts.

Never commit identifiable customer, patient, owner, address, payment or other confidential business data. Keep data dictionaries, schemas and blank templates in version control.
