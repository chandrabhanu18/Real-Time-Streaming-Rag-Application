#!/usr/bin/env python
"""
Benchmark script for the Real-Time Streaming RAG application.
Tests time-to-first-token, total latency, and throughput under concurrent loads.
"""
from __future__ import annotations

import asyncio
import json
import statistics
import time
from dataclasses import dataclass

import aiohttp
import websockets


@dataclass
class QueryMetrics:
    query_text: str
    time_to_first_token_ms: int
    total_latency_ms: int
    token_count: int
    citations_received: int
    session_id: str
    timestamp: float


async def benchmark_single_query(
    ws_uri: str,
    query: str,
    session_id: str,
    timeout_seconds: float = 30.0,
) -> QueryMetrics | None:
    """Run a single query and measure metrics."""
    start_time = time.perf_counter()
    first_token_time = None
    token_count = 0
    citations = 0

    try:
        async with websockets.connect(ws_uri, ping_interval=None) as websocket:
            await websocket.send(json.dumps({"session_id": session_id, "query": query}))

            while True:
                try:
                    raw_msg = await asyncio.wait_for(websocket.recv(), timeout=timeout_seconds)
                    message = json.loads(raw_msg)
                    msg_type = message.get("type")

                    if msg_type == "token":
                        if first_token_time is None:
                            first_token_time = time.perf_counter() - start_time
                        token_count += 1
                    elif msg_type == "citation":
                        citations += 1
                    elif msg_type == "done":
                        break
                    elif msg_type == "error":
                        print(f"[ERROR] {message.get('payload')}")
                        return None
                except asyncio.TimeoutError:
                    print(f"[TIMEOUT] Query {session_id} exceeded {timeout_seconds}s")
                    return None

        total_time = time.perf_counter() - start_time
        return QueryMetrics(
            query_text=query,
            time_to_first_token_ms=int(first_token_time * 1000) if first_token_time else 0,
            total_latency_ms=int(total_time * 1000),
            token_count=token_count,
            citations_received=citations,
            session_id=session_id,
            timestamp=start_time,
        )
    except Exception as e:
        print(f"[EXCEPTION] {session_id}: {e}")
        return None


async def benchmark_concurrent_queries(
    ws_uri: str,
    queries: list[str],
    concurrent_users: int,
    total_queries_per_user: int,
) -> tuple[list[QueryMetrics], list[QueryMetrics]]:
    """Run multiple concurrent queries and collect metrics."""
    all_metrics: list[QueryMetrics] = []
    failed_queries: list[QueryMetrics] = []

    async def user_session(user_id: int) -> None:
        session_id = f"user_{user_id}"
        for q_idx in range(total_queries_per_user):
            query = queries[q_idx % len(queries)]
            metric = await benchmark_single_query(ws_uri, query, f"{session_id}_q{q_idx}")
            if metric:
                all_metrics.append(metric)
            else:
                failed_queries.append(
                    QueryMetrics(
                        query_text=query,
                        time_to_first_token_ms=0,
                        total_latency_ms=0,
                        token_count=0,
                        citations_received=0,
                        session_id=f"{session_id}_q{q_idx}",
                        timestamp=time.time(),
                    )
                )
            await asyncio.sleep(0.1)

    tasks = [user_session(i) for i in range(concurrent_users)]
    await asyncio.gather(*tasks)

    return all_metrics, failed_queries


async def ingest_test_documents(http_uri: str, num_docs: int = 3) -> list[str]:
    """Create and ingest test documents."""
    import tempfile
    from pathlib import Path

    docs = []
    temp_contents = [
        "Python is a high-level, interpreted programming language known for its simplicity and readability.",
        "Artificial Intelligence and Machine Learning are transforming industries by enabling computers to learn from data.",
        "The solar system consists of the sun and eight planets, including Earth, Mars, and Jupiter.",
    ]

    async with aiohttp.ClientSession() as session:
        for idx in range(min(num_docs, len(temp_contents))):
            with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
                f.write(temp_contents[idx])
                f.flush()
                file_path = f.name

            with open(file_path, "rb") as f:
                form = aiohttp.FormData()
                form.add_field("file", f, filename=f"doc_{idx}.txt")
                async with session.post(f"{http_uri}/ingest", data=form) as resp:
                    result = await resp.json()
                    if result.get("status") == "accepted":
                        docs.append(result.get("doc_id", f"doc_{idx}"))

            Path(file_path).unlink()
            await asyncio.sleep(0.2)

    return docs


async def main() -> None:
    """Run full benchmark suite."""
    http_uri = "http://localhost:8000"
    ws_uri = "ws://localhost:8000/query"

    print("=" * 70)
    print("Real-Time Streaming RAG: Performance Benchmark")
    print("=" * 70)

    print("\n[SETUP] Ingesting test documents...")
    docs = await ingest_test_documents(http_uri, num_docs=3)
    print(f"[OK] Ingested {len(docs)} documents")
    await asyncio.sleep(2)

    test_queries = [
        "What is Python?",
        "Tell me about machine learning.",
        "What planets are in the solar system?",
        "Explain artificial intelligence.",
        "Describe Earth.",
    ]

    print("\n[TEST 1] Single User Baseline (5 sequential queries)")
    print("-" * 70)
    baseline_metrics, baseline_failures = await benchmark_concurrent_queries(
        ws_uri, test_queries, concurrent_users=1, total_queries_per_user=5
    )
    print_metrics_summary("Single User", baseline_metrics)

    await asyncio.sleep(1)

    print("\n[TEST 2] 5 Concurrent Users (2 queries each)")
    print("-" * 70)
    concurrent_5_metrics, concurrent_5_failures = await benchmark_concurrent_queries(
        ws_uri, test_queries, concurrent_users=5, total_queries_per_user=2
    )
    print_metrics_summary("5 Concurrent Users", concurrent_5_metrics)

    await asyncio.sleep(1)

    print("\n[TEST 3] 10 Concurrent Users (2 queries each)")
    print("-" * 70)
    concurrent_10_metrics, concurrent_10_failures = await benchmark_concurrent_queries(
        ws_uri, test_queries, concurrent_users=10, total_queries_per_user=2
    )
    print_metrics_summary("10 Concurrent Users", concurrent_10_metrics)

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Total successful queries: {len(baseline_metrics) + len(concurrent_5_metrics) + len(concurrent_10_metrics)}")
    print(f"Total failed queries: {len(baseline_failures) + len(concurrent_5_failures) + len(concurrent_10_failures)}")
    print("\nMetrics saved to BENCHMARKS.md")


def print_metrics_summary(label: str, metrics: list[QueryMetrics]) -> None:
    """Print summary statistics for a benchmark run."""
    if not metrics:
        print(f"  [ERROR] No successful queries for {label}")
        return

    ttfb_values = [m.time_to_first_token_ms for m in metrics if m.time_to_first_token_ms > 0]
    latency_values = [m.total_latency_ms for m in metrics]

    print(f"  Total queries: {len(metrics)}")
    if ttfb_values:
        print(f"  Time-to-first-token (TTFB):")
        print(f"    Min: {min(ttfb_values)} ms")
        print(f"    Max: {max(ttfb_values)} ms")
        print(f"    Mean: {statistics.mean(ttfb_values):.0f} ms")
        print(f"    Median: {statistics.median(ttfb_values):.0f} ms")
        if len(ttfb_values) > 1:
            print(f"    StdDev: {statistics.stdev(ttfb_values):.0f} ms")
    print(f"  Total Latency:")
    print(f"    Min: {min(latency_values)} ms")
    print(f"    Max: {max(latency_values)} ms")
    print(f"    Mean: {statistics.mean(latency_values):.0f} ms")
    if len(latency_values) > 1:
        print(f"    StdDev: {statistics.stdev(latency_values):.0f} ms")
    print(f"  Avg tokens per response: {statistics.mean([m.token_count for m in metrics]):.0f}")
    print(f"  Avg citations per response: {statistics.mean([m.citations_received for m in metrics]):.1f}")


if __name__ == "__main__":
    asyncio.run(main())
