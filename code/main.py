import csv
import json
import sys
from pathlib import Path

from tools import MarketingTools
from optimizer import build_performance, optimize_budget
from reasoning import (
    make_evidence_refs,
    make_decision_metrics,
    make_comparisons,
    make_creative_recommendations,
    make_rationale
)

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "dataset"
OUTPUT = ROOT / "output.csv"

OUTPUT_COLUMNS = [
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale"
]


def to_json(value):
    return json.dumps(value, ensure_ascii=False, default=str)


def process_case(tools, case_id):
    data = tools.retrieve_case(case_id)
    request = data["request"]

    performance = build_performance(data)
    allocations, unallocated = optimize_budget(data, performance)

    return {
        "case_id": case_id,
        "allocations_json": to_json(allocations),
        "unallocated_budget_usd": round(float(unallocated), 2),
        "decision_metrics_json": to_json(
            make_decision_metrics(performance, request)
        ),
        "creative_recommendations_json": to_json(
            make_creative_recommendations(data)
        ),
        "comparisons_json": to_json(make_comparisons(data)),
        "evidence_refs_json": to_json(make_evidence_refs(data)),
        "rationale": make_rationale(request, allocations, unallocated)
    }


def main():
    import pandas as pd

    requests = pd.read_csv(DATASET / "marketing_requests.csv")
    case_ids = requests["case_id"].dropna().astype(str).tolist()

    tools = MarketingTools()
    completed = 0
    failed = []

    try:
        with OUTPUT.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=OUTPUT_COLUMNS, lineterminator="\n")
            writer.writeheader()

            for index, case_id in enumerate(case_ids, start=1):
                try:
                    result = process_case(tools, case_id)
                    writer.writerow(result)
                    completed += 1
                except Exception as exc:
                    failed.append((case_id, str(exc)))
                    print(f"FAILED {case_id}: {exc}")

                if index % 25 == 0 or index == len(case_ids):
                    print(
                        f"Processed {index}/{len(case_ids)} "
                        f"| Successful: {completed} "
                        f"| Failed: {len(failed)}"
                    )

    finally:
        tools.close()

    print("\nRUN COMPLETE")
    print(f"Successful cases: {completed}")
    print(f"Failed cases: {len(failed)}")
    print(f"Output: {OUTPUT}")

    if failed:
        Path(ROOT / "failed_cases.json").write_text(
            json.dumps(
                [{"case_id": case_id, "error": error}
                 for case_id, error in failed],
                indent=2
            ),
            encoding="utf-8"
        )


if __name__ == "__main__":
    main()

