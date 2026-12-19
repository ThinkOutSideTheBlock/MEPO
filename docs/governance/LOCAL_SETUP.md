# Local Setup (WSL/Linux)

Recommended workspace: `~/work/MEPO` (or `/home/<user>/work/MEPO`). Keep the repository path stable; do not make a new directory for each version.

```bash
mkdir -p ~/work
cd ~/work
# After downloading the repository archive:
unzip MEPO-repo.zip
cd MEPO

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -c constraints.txt -e '.[test]'
python -m pytest -q
pytest -q
```

For subsequent work:

```bash
cd ~/work/MEPO
source .venv/bin/activate
git status --short
git switch -c feat/<short-task-name>
```

Do not put private customer or patient information in Git. Place approved de-identified extracts under `experiments/real_data/processed/` locally; that directory is git-ignored by default. Keep schemas, data dictionaries, and reproducible synthetic fixtures versioned.
