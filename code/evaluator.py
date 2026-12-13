import json
import pandas as pd


REQUIRED_COLUMNS = {
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale"
}


def evaluate_output(output_path, requests_path):
    output = pd.read_csv(output_path)
    requests = pd.read_csv(requests_path)

    report = {
        "total_cases": len(requests),
        "output_rows": len(output),
        "passed": 0,
        "failed": 0,
        "errors": []
    }

    if not REQUIRED_COLUMNS.issubset(output.columns):
        report["errors"].append("Missing required output columns.")

    if len(output) != len(requests):
        report["errors"].append("Output row count mismatch.")

    if output["case_id"].duplicated().any():
        report["errors"].append("Duplicate case IDs.")

    request_ids = set(requests["case_id"].astype(str))
    output_ids = set(output["case_id"].astype(str))

    if request_ids != output_ids:
        report["errors"].append("Case ID mismatch.")

    budgets = requests.set_index("case_id")["budget_usd"]

    for _, row in output.iterrows():
        case_errors = []
        case_id = str(row["case_id"])

        try:
            allocations = json.loads(row["allocations_json"])
            metrics = json.loads(row["decision_metrics_json"])
            creatives = json.loads(row["creative_recommendations_json"])
            comparisons = json.loads(row["comparisons_json"])
            evidence = json.loads(row["evidence_refs_json"])

            if not all(isinstance(x, list) for x in [
                allocations, metrics, creatives, comparisons, evidence
            ]):
                case_errors.append("JSON fields must contain arrays.")

            allocated = sum(
                float(x["allocation_usd"]) for x in allocations
            )
            unallocated = float(row["unallocated_budget_usd"])
            budget = float(budgets.loc[row["case_id"]])

            if abs(allocated + unallocated - budget) > 0.02:
                case_errors.append("Budget mismatch.")

            for item in allocations:
                if float(item["allocation_usd"]) <= 0:
                    case_errors.append("Non-positive allocation.")

                if not item.get("ad_variant_id") or not item.get("scope"):
                    case_errors.append("Invalid allocation structure.")

            for item in metrics:
                if not all(k in item for k in [
                    "ad_variant_id", "scope", "primary", "secondary"
                ]):
                    case_errors.append("Invalid decision metric structure.")

            for item in comparisons:
                if item.get("status") not in ["analyzed", "proposed"]:
                    case_errors.append("Invalid comparison status.")

            for item in evidence:
                if not item.get("source_id") or not item.get("detail"):
                    case_errors.append("Invalid evidence reference.")

        except Exception as exc:
            case_errors.append(str(exc))

        if case_errors:
            report["failed"] += 1
            report["errors"].append({
                "case_id": case_id,
                "issues": case_errors
            })
        else:
            report["passed"] += 1

    return report