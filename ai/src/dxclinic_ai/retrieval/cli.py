import argparse
import json
from pathlib import Path
from typing import Any

from dxclinic_ai.retrieval.corpus import load_corpus
from dxclinic_ai.retrieval.retriever import TfidfCorpusRetriever


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validasi dan query korpus lokal DxClinic")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--require-frozen", action="store_true")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("validate", help="Validasi sumber, checksum, dan chunking")
    query = subparsers.add_parser("query", help="Ambil evidence dengan TF-IDF cosine")
    query.add_argument("--query", required=True)
    query.add_argument("--top-k", type=int, default=5)
    query.add_argument("--min-score", type=float, default=0.0)
    return parser


def _print_json(value: dict[str, Any]) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    corpus = load_corpus(args.manifest, require_frozen=args.require_frozen)
    retriever = TfidfCorpusRetriever(corpus)
    result = retriever.to_public_dict()
    if args.command == "query":
        evidence = retriever.retrieve(
            args.query,
            top_k=args.top_k,
            min_score=args.min_score,
        )
        result["evidence"] = [item.to_dict() for item in evidence]
    _print_json(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
