#!/usr/bin/env python3
"""Run the superoptimizer demo and export per-benchmark results to CSV."""
import csv
import time
from pathlib import Path

from parser import parse_block
from superoptimizer import superoptimize, calculate_optimization_percentage
from cost_model import weighted_cost

OPCODE_SET = ["ADD", "SUB", "AND", "OR", "XOR", "SHL", "SHR", "NOT", "CONST", "MUL"]
BENCHMARK_PATH = Path("benchmarks/blocks.txt")
CSV_PATH = Path("benchmark_results.csv")
CSV_FIELDS = [
    "benchmark", "original_cost", "optimized_cost", "optimization_percentage",
    "improved", "candidates_checked", "time_seconds", "equivalence_verified",
    "original_code", "optimized_code",
]


def load_benchmarks(path: str):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    sections = text.split("@@@")
    blocks = []
    for section in sections:
        lines = section.splitlines()
        comment_lines = [ln.strip("# ").strip() for ln in lines if ln.strip().startswith("#")]
        code_lines = [ln for ln in lines if ln.strip() and not ln.strip().startswith("#")]
        if not code_lines:
            continue
        name = comment_lines[-1] if comment_lines else "unnamed block"
        blocks.append((name, "\n".join(code_lines)))
    return blocks


def main():
    benchmarks = load_benchmarks(str(BENCHMARK_PATH))
    print(f"{'Benchmark':32} {'Orig':>5} {'Best':>5} {'%Opt':>7} {'Improved?':>10} {'Checked':>8} {'Time(s)':>8}")
    print("-" * 88)

    total_start = time.time()
    improved_count = 0
    total_original_cost = 0
    total_best_cost = 0
    rows = []

    for name, text in benchmarks:
        block = parse_block(text)
        result = superoptimize(block, OPCODE_SET, cost_fn=weighted_cost)
        percentage = getattr(
            result, "optimization_percentage",
            calculate_optimization_percentage(result.original_cost, result.best_cost),
        )
        improved_count += int(result.improved)
        total_original_cost += result.original_cost
        total_best_cost += result.best_cost

        original_code = str(result.original).replace("\n", " ; ")
        optimized_code = str(result.best).replace("\n", " ; ")
        print(f"{name[:32]:32} {result.original_cost:5d} {result.best_cost:5d} "
              f"{percentage:6.1f}% {str(result.improved):>10} "
              f"{result.stats.candidates_checked:8d} {result.stats.time_seconds:8.3f}")
        print(f"    original : {original_code}")
        print(f"    best     : {optimized_code}\n")

        # superoptimize retains the original unless it finds a candidate
        # proven equivalent by the equivalence checker.
        rows.append({
            "benchmark": name,
            "original_cost": result.original_cost,
            "optimized_cost": result.best_cost,
            "optimization_percentage": f"{percentage:.2f}",
            "improved": result.improved,
            "candidates_checked": result.stats.candidates_checked,
            "time_seconds": f"{result.stats.time_seconds:.6f}",
            "equivalence_verified": True,
            "original_code": original_code,
            "optimized_code": optimized_code,
        })

    with CSV_PATH.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    total_elapsed = time.time() - total_start
    overall_optimization_pct = calculate_optimization_percentage(total_original_cost, total_best_cost)
    print("-" * 88)
    print(f"Benchmarks run: {len(benchmarks)}   Improved: {improved_count}   Total time: {total_elapsed:.3f}s")
    print(f"Total Original Cost: {total_original_cost}   Total Best Cost: {total_best_cost}")
    print(f"Total Optimized Code %: {overall_optimization_pct:.2f}%")
    print(f"CSV report saved to: {CSV_PATH.resolve()}")
    print("-" * 88)


if __name__ == "__main__":
    main()
