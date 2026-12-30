"""Run a single question without storing the query or its embedding."""
import argparse
import sys

from rag.retrieval.retriever import retrieve
from rag.retrieval.vector_search import SearchHit


def main() -> None:
    args = read_arguments()
    results = retrieve(args.question, args.top_k)
    print_results(results)


def read_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("question", nargs="?", default="How do I resolve DgnV8_0215?")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    if args.top_k < 1:
        parser.error("--top-k must be positive")
    return args


def print_results(hits: list[SearchHit]) -> None:
    for rank, hit in enumerate(hits, 1):
        print(f"{rank}. {hit.article_number} [{hit.chunk_index}] id={hit.chunk_id} "
              f"distance={hit.distance:.6f} similarity={hit.similarity:.6f} "
              f"codes={', '.join(hit.error_codes) or '-'}")
        print(f"   {hit.excerpt}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        reason = str(exc) if type(exc) is ValueError else type(exc).__name__
        sys.exit(f"Retrieval failed: {reason}")
