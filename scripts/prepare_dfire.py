"""Prepare a small YOLO dataset while keeping D-Fire's official test split separate."""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
from huggingface_hub import HfFileSystem


REPOSITORY = "badsaarow/d-fire"
TRAIN_BLOCKS = [(2, 1), (2, 2), (3, 3), (6, 3), (7, 0), (8, 2), (4, 0)]
# These official-test row groups contain each image category; the final sample is balanced.
TEST_BLOCKS = [(0, 2), (1, 0), (2, 0), (0, 3)]
CATEGORIES = ("none", "smoke", "fire", "smoke+fire")
CLASS_NAMES = {0: "smoke", 1: "fire"}


def image_category(row: dict[str, Any]) -> str:
    classes: set[int] = set()
    label = row.get("label") or ""
    for line in label.splitlines():
        fields = line.split()
        if not fields:
            continue
        class_id = int(fields[0])
        if class_id not in CLASS_NAMES:
            raise ValueError(f"Unexpected D-Fire class id: {class_id}")
        classes.add(class_id)
    if classes == {0, 1}:
        return "smoke+fire"
    if classes == {0}:
        return "smoke"
    if classes == {1}:
        return "fire"
    return "none"


def read_blocks(
    filesystem: HfFileSystem, split: str, blocks: list[tuple[int, int]]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    shard_count = 9 if split == "train" else 3
    for shard, row_group in blocks:
        remote_path = (
            f"datasets/{REPOSITORY}/data/"
            f"{split}-{shard:05d}-of-{shard_count:05d}.parquet"
        )
        with filesystem.open(remote_path, "rb") as stream:
            parquet_file = pq.ParquetFile(stream)
            if row_group >= parquet_file.metadata.num_row_groups:
                raise ValueError(f"Missing row group {row_group} in {remote_path}")
            table = parquet_file.read_row_group(row_group)
        block_rows = table.to_pylist()
        rows.extend(block_rows)
        print(f"Read {len(block_rows)} {split} rows from shard {shard}, group {row_group}")
    return rows


def stratified_sample(
    rows: list[dict[str, Any]], per_category: int, rng: random.Random
) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[image_category(row)].append(row)

    selected: list[dict[str, Any]] = []
    for category in CATEGORIES:
        candidates = grouped[category]
        if len(candidates) < per_category:
            raise ValueError(
                f"Only {len(candidates)} {category!r} images available; "
                f"need {per_category}."
            )
        rng.shuffle(candidates)
        selected.extend(candidates[:per_category])
    rng.shuffle(selected)
    return selected


def split_train_validation(
    rows: list[dict[str, Any]], validation_fraction: float, rng: random.Random
) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[image_category(row)].append(row)

    train: list[dict[str, Any]] = []
    validation: list[dict[str, Any]] = []
    for category in CATEGORIES:
        category_rows = grouped[category]
        rng.shuffle(category_rows)
        validation_count = max(1, round(len(category_rows) * validation_fraction))
        validation.extend(category_rows[:validation_count])
        train.extend(category_rows[validation_count:])
    rng.shuffle(train)
    rng.shuffle(validation)
    return {"train": train, "val": validation}


def validate_label_text(label: str) -> None:
    for line_number, line in enumerate(label.splitlines(), start=1):
        fields = line.split()
        if len(fields) != 5:
            raise ValueError(f"Expected 5 YOLO fields on label line {line_number}")
        class_id = int(fields[0])
        if class_id not in CLASS_NAMES:
            raise ValueError(f"Unexpected D-Fire class id: {class_id}")
        coordinates = [float(value) for value in fields[1:]]
        if any(value < 0 or value > 1 for value in coordinates):
            raise ValueError(f"Non-normalized YOLO coordinate on line {line_number}")


def write_split(
    root: Path, split: str, rows: list[dict[str, Any]]
) -> dict[str, int]:
    images_dir = root / split / "images"
    labels_dir = root / split / "labels"
    images_dir.mkdir(parents=True)
    labels_dir.mkdir(parents=True)
    categories: Counter[str] = Counter()
    filenames: set[str] = set()

    for row in rows:
        filename = str(row["filename"])
        if Path(filename).name != filename or "/" in filename or "\\" in filename:
            raise ValueError(f"Unsafe image filename: {filename!r}")
        stem = Path(filename).stem
        if stem in filenames:
            raise ValueError(f"Duplicate image filename in {split}: {filename}")
        filenames.add(stem)

        label = row.get("label") or ""
        validate_label_text(label)
        image = row.get("image")
        image_bytes = image.get("bytes") if isinstance(image, dict) else None
        if not isinstance(image_bytes, bytes):
            raise ValueError(f"Image bytes missing for {filename}")

        (images_dir / f"{stem}.jpg").write_bytes(image_bytes)
        (labels_dir / f"{stem}.txt").write_text(label, encoding="utf-8")
        categories[image_category(row)] += 1
    return dict(categories)


def prepare_dataset(
    output: Path, seed: int, train_per_category: int, test_per_category: int
) -> None:
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(
            f"{output} is not empty. Choose another output directory to avoid overwriting data."
        )

    rng = random.Random(seed)
    filesystem = HfFileSystem()
    train_rows = read_blocks(filesystem, "train", TRAIN_BLOCKS)
    selected_train = stratified_sample(train_rows, train_per_category, rng)
    splits = split_train_validation(selected_train, 0.15, rng)

    test_rows = read_blocks(filesystem, "test", TEST_BLOCKS)
    splits["test"] = stratified_sample(test_rows, test_per_category, rng)

    output.mkdir(parents=True, exist_ok=True)
    counts = {
        split: write_split(output, split, rows) for split, rows in splits.items()
    }
    data_yaml = (
        f'path: "{output.resolve().as_posix()}"\n'
        "train: train/images\n"
        "val: val/images\n"
        "test: test/images\n"
        "names:\n"
        "  0: smoke\n"
        "  1: fire\n"
    )
    (output / "data.yaml").write_text(data_yaml, encoding="utf-8")
    manifest = {
        "source": f"https://huggingface.co/datasets/{REPOSITORY}",
        "upstream_source": "https://github.com/gaia-solutions-on-demand/DFireDataset",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "train_row_groups": TRAIN_BLOCKS,
        "official_test_row_groups": TEST_BLOCKS,
        "samples_per_category": {
            "train_and_validation": train_per_category,
            "test": test_per_category,
        },
        "split_counts_by_category": counts,
        "license_note": (
            "See upstream D-Fire license and per-image source terms. "
            "Do not redistribute the downloaded sample without checking those terms."
        ),
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    for split, category_counts in counts.items():
        print(f"{split}: {category_counts}")
    print(f"YOLO dataset config: {output / 'data.yaml'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/raw/dfire_yolo"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--train-per-category", type=int, default=250)
    parser.add_argument("--test-per-category", type=int, default=80)
    args = parser.parse_args()
    if args.train_per_category < 2:
        parser.error("--train-per-category must be at least 2")
    if args.test_per_category < 1:
        parser.error("--test-per-category must be at least 1")
    prepare_dataset(
        args.output,
        args.seed,
        args.train_per_category,
        args.test_per_category,
    )


if __name__ == "__main__":
    main()
