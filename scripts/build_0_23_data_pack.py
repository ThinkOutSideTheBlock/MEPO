"""Build the MEPO 0.23 data/schema/documentation handoff pack."""
from __future__ import annotations

import argparse
import hashlib
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True, help="Destination directory for the unpacked data pack")
    parser.add_argument("--zip-path", type=Path, help="Optional destination ZIP path")
    args = parser.parse_args()

    destination = args.output_dir.resolve()
    if destination == ROOT or ROOT in destination.parents:
        raise SystemExit("output directory must be outside the source repository")
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)

    for folder in ("data/templates", "schemas", "docs", "outputs/0.23"):
        source = ROOT / folder
        if source.exists():
            shutil.copytree(source, destination / folder)
    shutil.copy2(ROOT / "README_DATA_PACK.md", destination / "README_DATA_PACK.md")

    files = []
    for path in sorted(destination.rglob("*")):
        if not path.is_file() or path.name == "MANIFEST.sha256":
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        files.append(f"{digest}  {path.relative_to(destination).as_posix()}")
    (destination / "MANIFEST.sha256").write_text("\n".join(files) + "\n", encoding="utf-8")

    if args.zip_path:
        zip_path = args.zip_path.resolve()
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        if zip_path.exists():
            zip_path.unlink()
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(destination.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(destination.parent).as_posix())
    print(f"Data pack files: {len(files)}")
    print(f"CSV templates: {len(list((destination / 'data/templates').rglob('*.csv')))}")
    print(f"JSON templates: {len(list((destination / 'data/templates').rglob('*.json')))}")
    print(f"JSON Schemas: {len(list((destination / 'schemas').rglob('*.schema.json')))}")
    if args.zip_path:
        print(f"ZIP: {zip_path}")
    print(f"Directory: {destination}")


if __name__ == "__main__":
    main()
