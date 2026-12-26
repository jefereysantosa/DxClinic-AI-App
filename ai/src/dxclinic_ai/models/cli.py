import argparse
from pathlib import Path

from dxclinic_ai.models.training import run_naive_bayes_training


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Train DxClinic learning-core baselines")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("ai/configs/models/naive_bayes.yaml"),
    )
    parser.add_argument(
        "--model",
        choices=["naive-bayes"],
        default="naive-bayes",
    )
    parser.add_argument("--force", action="store_true", help="Retrain even if artifacts are valid")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.model == "naive-bayes":
        manifest = run_naive_bayes_training(args.config, args.root, args.force)
    else:
        raise ValueError(f"Unsupported model: {args.model}")
    metrics = manifest["development_metrics"]
    print(f"Model status: {manifest['status']}")
    print(f"Top-1 recall: {metrics['top_k_recall']['1']:.6f}")
    print(f"Top-3 recall: {metrics['top_k_recall']['3']:.6f}")
    print(f"Macro-F1: {metrics['macro_f1']:.6f}")
    print(f"Multiclass Brier score: {metrics['multiclass_brier_score']:.6f}")
    print(f"Top-label ECE: {metrics['calibration']['expected_calibration_error']:.6f}")
    print(f"Model artifact: {manifest['artifacts']['model']['path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
