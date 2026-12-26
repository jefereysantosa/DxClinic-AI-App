import argparse
from pathlib import Path

from dxclinic_ai.models.conformal_training import run_conformal_training
from dxclinic_ai.models.dual_pass_training import run_dual_pass_active_training
from dxclinic_ai.models.gate_training import run_uncertainty_gate_training
from dxclinic_ai.models.ood_training import run_ood_training
from dxclinic_ai.models.training import run_naive_bayes_training
from dxclinic_ai.models.uncertainty_evaluation import run_uncertainty_evaluation


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Train DxClinic learning-core models")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--config", type=Path)
    parser.add_argument(
        "--model",
        choices=[
            "naive-bayes",
            "dual-pass-active",
            "conformal",
            "ood",
            "uncertainty-gate",
            "uncertainty-evaluation",
        ],
        default="naive-bayes",
    )
    parser.add_argument("--force", action="store_true", help="Retrain even if artifacts are valid")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.model == "naive-bayes":
        config = args.config or Path("ai/configs/models/naive_bayes.yaml")
        manifest = run_naive_bayes_training(config, args.root, args.force)
        metrics = manifest["development_metrics"]
        print(f"Top-1 recall: {metrics['top_k_recall']['1']:.6f}")
        print(f"Top-3 recall: {metrics['top_k_recall']['3']:.6f}")
        print(f"Macro-F1: {metrics['macro_f1']:.6f}")
        print(f"Multiclass Brier score: {metrics['multiclass_brier_score']:.6f}")
        print(f"Top-label ECE: {metrics['calibration']['expected_calibration_error']:.6f}")
    elif args.model == "dual-pass-active":
        config = args.config or Path("ai/configs/models/dual_pass_active.yaml")
        manifest = run_dual_pass_active_training(config, args.root, args.force)
        evaluation = manifest["development_evaluation"]
        final = evaluation["strategies"]["full"]["recall_by_question_count"][-1]
        comparison = evaluation["final_comparisons"]["full_minus_random"]
        print(f"Final top-1 recall: {final['top_1_recall']:.6f}")
        print(f"Final top-3 recall: {final['top_3_recall']:.6f}")
        print(f"Mean question cost: {final['mean_cost']:.6f}")
        print(f"Top-1 improvement over random: {comparison['top_1_recall']:.6f}")
    elif args.model == "conformal":
        config = args.config or Path("ai/configs/models/uncertainty.yaml")
        manifest = run_conformal_training(config, args.root, args.force)
        metrics = manifest["development_audit"]
        print(f"Development coverage: {metrics['coverage']:.6f}")
        print(f"Mean prediction-set size: {metrics['mean_prediction_set_size']:.6f}")
        print(f"Abstention rate: {metrics['abstention_rate']:.6f}")
        print(f"Selective risk: {metrics['selective_risk']['top_1_error']}")
    elif args.model == "ood":
        config = args.config or Path("ai/configs/models/uncertainty.yaml")
        manifest = run_ood_training(config, args.root, args.force)
        development = manifest["development_in_distribution"]
        age_shift = manifest["development_age_shift"]
        evidence_shift = manifest["development_evidence_shift"]
        print(f"Development warning rate: {development['warning_rate']:.6f}")
        print(f"Age-shift warning rate: {age_shift['warning_rate']:.6f}")
        print(f"Evidence-shift warning rate: {evidence_shift['warning_rate']:.6f}")
        print(f"OOD threshold: {development['threshold']:.6f}")
    elif args.model == "uncertainty-gate":
        config = args.config or Path("ai/configs/models/uncertainty.yaml")
        manifest = run_uncertainty_gate_training(config, args.root, args.force)
        metrics = manifest["development_audit"]
        print(f"Development coverage: {metrics['coverage']:.6f}")
        print(f"OOD warning rate: {metrics['ood_warning_rate']:.6f}")
        print(f"Abstention rate: {metrics['abstention_rate']:.6f}")
        print(f"Selective risk: {metrics['selective_risk']['top_1_error']}")
    elif args.model == "uncertainty-evaluation":
        config = args.config or Path("ai/configs/models/uncertainty.yaml")
        manifest = run_uncertainty_evaluation(config, args.root, args.force)
        evaluation = manifest["evaluation"]["development_variants"]["full"]
        point = evaluation["point"]
        interval = evaluation["confidence_interval_95"]["coverage"]
        print(f"Development coverage: {point['coverage']:.6f}")
        print(f"95% CI: [{interval['lower']:.6f}, {interval['upper']:.6f}]")
        print(f"Abstention rate: {point['abstention_rate']:.6f}")
    else:
        raise ValueError(f"Unsupported model: {args.model}")
    print(f"Model status: {manifest['status']}")
    print(f"Artifacts: {manifest['artifacts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
