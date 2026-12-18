"""Measure retrieval quality on question and expected-source pairs.

For each question the script retrieves the top chunks and asks: does a retrieved chunk
come from the expected file AND contain the text that answers the question? That is a
stricter test than "right file". It needs no LLM and no API key.

Run from the backend folder:

    uv run python -m eval.run_eval
    uv run python -m eval.run_eval --k 5 --chunk-size 800 --chunk-overlap 150
    uv run python -m eval.run_eval --pgvector postgresql://user@localhost/scratch_db

The default store is in memory. With --pgvector, use a scratch database: the script adds
the corpus files, and replaces files that have the same names.
"""

import argparse
import json
import statistics
import time
from pathlib import Path

from app.config import Settings
from app.embeddings import FastEmbedEmbedder
from app.rag import ingest, retrieve
from app.store import MemoryStore, PgVectorStore

HERE = Path(__file__).parent
KS = (1, 3, 5)


def norm(s: str) -> str:
    return " ".join(s.split()).lower()


def main() -> None:
    d = Settings()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--k", type=int, default=max(KS), help="how many chunks to retrieve (default 5)")
    ap.add_argument("--chunk-size", type=int, default=d.chunk_size)
    ap.add_argument("--chunk-overlap", type=int, default=d.chunk_overlap)
    ap.add_argument("--model", default=Settings.from_env().embedding_model, help="embedding model (default: EMBEDDING_MODEL)")
    ap.add_argument("--pgvector", metavar="URL", help="use Postgres at this URL instead of memory")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    args = ap.parse_args()

    dataset = [json.loads(line) for line in (HERE / "dataset.jsonl").read_text().splitlines() if line.strip()]

    t0 = time.perf_counter()
    embedder = FastEmbedEmbedder(args.model)
    t_model = time.perf_counter() - t0

    store = PgVectorStore(args.pgvector, embedder.dim) if args.pgvector else MemoryStore()
    t0 = time.perf_counter()
    chunk_total = 0
    files = sorted((HERE / "corpus").glob("*.md"))
    for f in files:
        chunk_total += ingest(f.name, f.read_bytes(), embedder, store, args.chunk_size, args.chunk_overlap).chunks
    t_ingest = time.perf_counter() - t0

    ranks_chunk: list[int | None] = []  # rank of the first chunk with the answer, or None
    ranks_file: list[int | None] = []
    misses = []
    latencies = []
    for row in dataset:
        t0 = time.perf_counter()
        hits = retrieve(row["question"], embedder, store, args.k)
        latencies.append((time.perf_counter() - t0) * 1000)
        want = norm(row["answer_text"])
        chunk_rank = next(
            (i for i, h in enumerate(hits, 1) if h.filename == row["expected_file"] and want in norm(h.text)), None
        )
        file_rank = next((i for i, h in enumerate(hits, 1) if h.filename == row["expected_file"]), None)
        ranks_chunk.append(chunk_rank)
        ranks_file.append(file_rank)
        if chunk_rank is None:
            misses.append(
                {"question": row["question"], "expected": row["expected_file"], "got": [h.filename for h in hits]}
            )

    def hit_rate(ranks: list[int | None], k: int) -> float:
        return sum(1 for r in ranks if r is not None and r <= k) / len(ranks)

    mrr = statistics.fmean(1 / r if r else 0 for r in ranks_chunk)
    result = {
        "embedding_model": args.model,
        "store": "pgvector" if args.pgvector else "memory",
        "chunk_size": args.chunk_size,
        "chunk_overlap": args.chunk_overlap,
        "questions": len(dataset),
        "documents": len(files),
        "chunks": chunk_total,
        "hit_rate_chunk": {f"@{k}": hit_rate(ranks_chunk, k) for k in KS if k <= args.k},
        "hit_rate_file": {f"@{k}": hit_rate(ranks_file, k) for k in KS if k <= args.k},
        "mrr_chunk": mrr,
        "seconds": {"model_load": t_model, "ingest": t_ingest},
        "query_ms": {"median": statistics.median(latencies), "max": max(latencies)},
        "misses": misses,
    }

    if args.json:
        print(json.dumps(result, indent=2))
        return

    print(f"model      {args.model}")
    print(f"store      {result['store']}")
    print(f"corpus     {len(files)} files, {chunk_total} chunks (size {args.chunk_size}, overlap {args.chunk_overlap})")
    print(f"questions  {len(dataset)}\n")
    print("            " + "".join(f"hit@{k:<5}" for k in KS if k <= args.k))
    print("answer chunk" + "".join(f"{v:<9.0%}" for v in result["hit_rate_chunk"].values()))
    print("right file  " + "".join(f"{v:<9.0%}" for v in result["hit_rate_file"].values()))
    print(f"\nMRR (answer chunk)  {mrr:.3f}")
    print(f"ingest {t_ingest:.1f} s, model load {t_model:.1f} s, query median {result['query_ms']['median']:.0f} ms")
    for m in misses:
        print(f"\nMISS  {m['question']}\n      expected {m['expected']}, got {m['got']}")


if __name__ == "__main__":
    main()
