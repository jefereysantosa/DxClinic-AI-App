import argparse
from pathlib import Path

from dxclinic_ai.data.config import DataConfig, load_yaml
from dxclinic_ai.data.guidelines import ingest_guidelines
from dxclinic_ai.data.preprocessing import prepare_dataset
from dxclinic_ai.data.source import build_inventory, download_dataset, verify_raw_files
from dxclinic_ai.data.vignette_review import apply_vignette_reviews, create_review_pack
from dxclinic_ai.data.vignettes import generate_ddxplus_vignettes
from dxclinic_ai.evaluation.protocol import (
    pending_test_requirements,
    validate_development_protocol,
    validate_experiment_alignment,
)
from dxclinic_ai.uncertainty.config import load_uncertainty_settings


def _config(args: argparse.Namespace) -> DataConfig:
    config = DataConfig(args.config, args.root)
    config.validate()
    return config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Reproducible DDXPlus data pipeline")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("ai/configs/data/ddxplus.yaml"),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    download = subparsers.add_parser("download", help="Download and verify raw source files")
    download.add_argument("--file", action="append", dest="files")
    download.add_argument("--force", action="store_true")

    subparsers.add_parser("verify", help="Verify raw files without modifying them")
    subparsers.add_parser("inventory", help="Create source and split manifests")

    prepare = subparsers.add_parser("prepare", help="Build sparse features and labels")
    prepare.add_argument("--force", action="store_true")

    subparsers.add_parser("check-config", help="Validate configs without requiring raw data")

    vignettes = subparsers.add_parser(
        "vignettes",
        help="Generate pending-review derived vignettes from DDXPlus train",
    )
    vignettes.add_argument("--sample-count", type=int, default=8)
    vignettes.add_argument("--seed", type=int, default=2026)
    vignettes.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/vignettes/ddxplus-derived-development-v1.yaml"),
    )

    guidelines = subparsers.add_parser(
        "guidelines",
        help="Download permitted guideline candidates into a pending-review manifest",
    )
    guidelines.add_argument(
        "--registry",
        type=Path,
        default=Path("knowledge_base/manifests/guideline-candidates.yaml"),
    )
    guidelines.add_argument("--corpus-dir", type=Path, default=Path("knowledge_base/corpus"))
    guidelines.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/guidelines/cdc-respiratory-candidate-v1.yaml"),
    )
    guidelines.add_argument("--timeout-seconds", type=float, default=30.0)

    review_pack = subparsers.add_parser(
        "vignette-review-pack",
        help="Create a per-case human review pack for pending derived vignettes",
    )
    review_pack.add_argument(
        "--draft",
        type=Path,
        default=Path("artifacts/vignettes/ddxplus-derived-development-v1.yaml"),
    )
    review_pack.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/vignettes/ddxplus-derived-development-v1.review.yaml"),
    )

    apply_review = subparsers.add_parser(
        "apply-vignette-review",
        help="Write approved vignettes after all human decisions are complete",
    )
    apply_review.add_argument(
        "--draft",
        type=Path,
        default=Path("artifacts/vignettes/ddxplus-derived-development-v1.yaml"),
    )
    apply_review.add_argument("--reviews", type=Path, required=True)
    apply_review.add_argument(
        "--output",
        type=Path,
        default=Path("data/vignettes/ddxplus-derived-development-v1.yaml"),
    )
    apply_review.add_argument("--version", default="ddxplus-derived-development-v1")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = _config(args)

    if args.command == "download":
        selected = set(args.files) if args.files else None
        records = download_dataset(config, selected, args.force)
        print(f"Verified {len(records)} downloaded files")
        return 0

    if args.command == "verify":
        records = verify_raw_files(config)
        for record in records:
            print(f"{record['name']}: sha256={record['sha256']}")
        return 0

    if args.command == "inventory":
        inventory = build_inventory(config)
        print(f"Inventory: {config.inventory_path}")
        print(f"Split manifest: {config.split_manifest_path}")
        print(f"Verified counts: {inventory['counts']}")
        return 0

    if args.command == "prepare":
        manifest = prepare_dataset(config, args.force)
        print(f"Preprocessing status: {manifest['status']}")
        print(f"Total cases: {manifest['total_case_count']}")
        return 0

    if args.command == "vignettes":
        manifest = generate_ddxplus_vignettes(
            config,
            output_path=args.output,
            sample_count=args.sample_count,
            seed=args.seed,
        )
        print(f"Derived vignettes: {len(manifest['vignettes'])}")
        print("Review status: pending")
        print(f"Draft manifest: {args.output}")
        return 0

    if args.command == "guidelines":

        def resolve(path: Path) -> Path:
            return path if path.is_absolute() else config.root / path

        result = ingest_guidelines(
            registry_path=resolve(args.registry),
            corpus_dir=resolve(args.corpus_dir),
            output_path=resolve(args.output),
            timeout_seconds=args.timeout_seconds,
        )
        print(f"Ingested guideline candidates: {len(result['documents'])}")
        print("Review status: pending")
        print(f"Draft corpus manifest: {args.output}")
        return 0

    if args.command == "vignette-review-pack":
        draft = args.draft if args.draft.is_absolute() else config.root / args.draft
        output = args.output if args.output.is_absolute() else config.root / args.output
        pack = create_review_pack(draft, output)
        print(f"Vignettes awaiting review: {len(pack['reviews'])}")
        print(f"Review pack: {args.output}")
        return 0

    if args.command == "apply-vignette-review":
        paths = {
            name: value if value.is_absolute() else config.root / value
            for name, value in {
                "draft": args.draft,
                "reviews": args.reviews,
                "output": args.output,
            }.items()
        }
        manifest = apply_vignette_reviews(
            draft_path=paths["draft"],
            reviews_path=paths["reviews"],
            output_path=paths["output"],
            vignette_version=args.version,
        )
        print(f"Approved vignettes: {len(manifest['vignettes'])}")
        print(f"Reviewed manifest: {args.output}")
        return 0

    if args.command == "check-config":
        protocol = load_yaml(config.protocol_path)
        validate_development_protocol(protocol)
        experiment = load_yaml(config.resolve("ai/configs/experiments/full_system.yaml"))
        validate_experiment_alignment(experiment, protocol)
        settings = load_uncertainty_settings(
            config.resolve("ai/configs/models/uncertainty.yaml"),
            config.protocol_path,
        )
        pending = pending_test_requirements(protocol)
        print("Dataset, protocol parameters, and experiment alignment are valid")
        print(f"Conformal config is valid: {settings.model_name}")
        print(
            "Parameters: "
            f"alpha={protocol['conformal']['alpha']}, "
            f"lambda={protocol['active_learning']['disagreement_weight']}, "
            f"mu={protocol['active_learning']['red_flag_weight']}, "
            f"epsilon={protocol['active_learning']['epsilon']}"
        )
        print("Test evaluation remains locked pending: " + ", ".join(pending))
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
