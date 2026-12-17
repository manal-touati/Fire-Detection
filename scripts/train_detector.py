"""Train YOLO on the prepared D-Fire sample and evaluate its official test subset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def train_and_evaluate(
    dataset_yaml: Path,
    model_name: str,
    epochs: int,
    image_size: int,
    batch_size: int,
    project_dir: Path,
    run_name: str,
) -> Path:
    if not dataset_yaml.is_file():
        raise FileNotFoundError(
            f"Dataset config not found: {dataset_yaml}. "
            "Run scripts/prepare_dfire.py first."
        )

    import torch
    from ultralytics import YOLO

    device = "0" if torch.cuda.is_available() else "cpu"
    print(f"Training device: {device}")
    model = YOLO(model_name)
    model.train(
        data=str(dataset_yaml),
        epochs=epochs,
        imgsz=image_size,
        batch=batch_size,
        device=device,
        workers=0,
        project=str(project_dir.resolve()),
        name=run_name,
        exist_ok=False,
        cache=False,
    )

    trainer = model.trainer
    if trainer is None or not trainer.best:
        raise RuntimeError("Training completed without a best checkpoint")
    best_checkpoint = Path(trainer.best)
    if not best_checkpoint.is_file():
        raise FileNotFoundError(f"Best checkpoint is missing: {best_checkpoint}")

    report_path = Path(trainer.save_dir) / "test_metrics.json"
    return evaluate_checkpoint(
        dataset_yaml=dataset_yaml,
        checkpoint=best_checkpoint,
        image_size=image_size,
        batch_size=batch_size,
        report_path=report_path,
        device=device,
        epochs=epochs,
    )


def evaluate_checkpoint(
    dataset_yaml: Path,
    checkpoint: Path,
    image_size: int,
    batch_size: int,
    report_path: Path,
    device: str | None = None,
    epochs: int | None = None,
) -> Path:
    if not dataset_yaml.is_file():
        raise FileNotFoundError(f"Dataset config not found: {dataset_yaml}")
    if not checkpoint.is_file():
        raise FileNotFoundError(f"Model checkpoint not found: {checkpoint}")

    import torch
    from ultralytics import YOLO

    if device is None:
        device = "0" if torch.cuda.is_available() else "cpu"
    model = YOLO(str(checkpoint))
    metrics = model.val(
        data=str(dataset_yaml),
        split="test",
        imgsz=image_size,
        batch=batch_size,
        device=device,
        workers=0,
        plots=True,
    )
    class_ids = metrics.box.ap_class_index.tolist()
    class_values = {
        "precision": metrics.box.p.tolist(),
        "recall": metrics.box.r.tolist(),
        "mAP50": metrics.box.ap50.tolist(),
        "mAP50-95": metrics.box.ap.tolist(),
    }
    if any(len(values) != len(class_ids) for values in class_values.values()):
        raise RuntimeError("Per-class metrics do not align with evaluated classes")

    per_class_metrics: dict[str, dict[str, float]] = {}
    for position, class_id in enumerate(class_ids):
        class_name = model.names.get(class_id)
        if class_name is None:
            raise RuntimeError(f"No class name found for class index {class_id}")
        per_class_metrics[class_name] = {
            metric_name: float(values[position])
            for metric_name, values in class_values.items()
        }

    report: dict[str, object] = {
        "dataset_yaml": str(dataset_yaml.resolve()),
        "checkpoint": str(checkpoint.resolve()),
        "device": device,
        "image_size": image_size,
        "test_split": "official D-Fire test, balanced subset",
        "metrics": {
            key: float(value) for key, value in metrics.results_dict.items()
        },
        "per_class_metrics": per_class_metrics,
    }
    if epochs is not None:
        report["epochs"] = epochs
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["metrics"], indent=2))
    print(json.dumps(report["per_class_metrics"], indent=2))
    print(f"Saved evaluation report: {report_path}")
    return report_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data", type=Path, default=Path("data/raw/dfire_yolo/data.yaml")
    )
    parser.add_argument("--model", default="yolo11n.pt")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--imgsz", type=int, default=416)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--project", type=Path, default=Path("runs/fire_detection"))
    parser.add_argument("--name", default="landiras-dfire")
    parser.add_argument(
        "--eval-checkpoint",
        type=Path,
        help="Evaluate an existing checkpoint without retraining",
    )
    args = parser.parse_args()
    if args.epochs < 1:
        parser.error("--epochs must be positive")
    if args.imgsz < 32:
        parser.error("--imgsz must be at least 32")
    if args.batch < 1:
        parser.error("--batch must be positive")
    if args.eval_checkpoint:
        run_dir = (
            args.eval_checkpoint.parent.parent
            if args.eval_checkpoint.parent.name == "weights"
            else args.eval_checkpoint.parent
        )
        evaluate_checkpoint(
            dataset_yaml=args.data,
            checkpoint=args.eval_checkpoint,
            image_size=args.imgsz,
            batch_size=args.batch,
            report_path=run_dir / "test_metrics.json",
        )
    else:
        train_and_evaluate(
            args.data,
            args.model,
            args.epochs,
            args.imgsz,
            args.batch,
            args.project,
            args.name,
        )


if __name__ == "__main__":
    main()
