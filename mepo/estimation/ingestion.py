"""Small, deterministic CSV ingestion helpers for canonical MEPO data contracts."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Annotated, TypeVar, Type, get_args, get_origin

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


def _contains_strict_int(annotation) -> bool:
    """Return true for StrictInt, including optional/union-wrapped fields."""
    origin = get_origin(annotation)
    if origin is Annotated:
        base, *metadata = get_args(annotation)
        return (base is int and any(getattr(item, "strict", False) for item in metadata)) or _contains_strict_int(base)
    if origin is not None:
        return any(_contains_strict_int(item) for item in get_args(annotation))
    return False


class CSVValidationError(ValueError):
    """Raised with row-level context when a CSV fails its model contract."""


def _contains_list(annotation) -> bool:
    """Return true for list fields, including optional/union-wrapped lists."""
    origin = get_origin(annotation)
    if origin is list:
        return True
    if origin is not None:
        return any(_contains_list(item) for item in get_args(annotation))
    return False


def read_validated_csv(path: str | Path, model: Type[T]) -> list[T]:
    path = Path(path)
    records: list[T] = []
    errors: list[str] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise CSVValidationError(f"{path}: missing CSV header")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise CSVValidationError(f"{path}: duplicate CSV column names")
        expected = set(model.model_fields)
        missing = expected - set(reader.fieldnames)
        extra = set(reader.fieldnames) - expected
        if missing or extra:
            raise CSVValidationError(
                f"{path}: schema columns mismatch; missing={sorted(missing)}, extra={sorted(extra)}"
            )
        for row_number, raw in enumerate(reader, start=2):
            payload = {}
            for key, value in raw.items():
                if value == "" and not model.model_fields[key].is_required():
                    # Empty optional/defaulted cells mean "not supplied"; let
                    # Pydantic apply its declared default (often None or 1.0).
                    continue
                if value == "":
                    payload[key] = None
                elif _contains_list(model.model_fields[key].annotation):
                    try:
                        payload[key] = json.loads(value)
                    except json.JSONDecodeError:
                        payload[key] = value  # Pydantic will reject a non-JSON list cell.
                elif (
                    model.model_fields[key].annotation is int
                    and any(getattr(meta, "strict", False) for meta in model.model_fields[key].metadata)
                ) or _contains_strict_int(model.model_fields[key].annotation):
                    if not re.fullmatch(r"[+-]?\d+", value.strip()):
                        payload[key] = value  # Pydantic will produce a strict integer error.
                    else:
                        payload[key] = int(value)
                else:
                    payload[key] = value
            try:
                records.append(model.model_validate(payload))
            except ValidationError as exc:
                errors.append(f"row {row_number}: {exc}")
    if errors:
        raise CSVValidationError(f"{path}: {len(errors)} invalid row(s):\n" + "\n".join(errors))
    return records


def write_records_csv(path: str | Path, records: list[BaseModel], columns: list[str] | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if columns is None:
        columns = list(type(records[0]).model_fields) if records else []
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=columns, quoting=csv.QUOTE_NONNUMERIC, lineterminator="\n"
        )
        writer.writeheader()
        for record in records:
            payload = record.model_dump(mode="json")
            writer.writerow({key: payload.get(key) if payload.get(key) is not None else "" for key in columns})
