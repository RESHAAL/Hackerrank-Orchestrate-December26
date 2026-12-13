import json
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = pd.read_csv(ROOT / "output.csv")
REQUESTS = pd.read_csv(ROOT / "dataset" / "marketing_requests.csv")

budgets = REQUESTS.set_index("case_id")["budget_usd"]
verdicts = []

for _, row in OUTPUT.iterrows():
    case_id = row["case_id"]
    steps = []
    issues = []

    try:
        allocations = json.loads(row["allocations_json"])
        metrics = json.loads(row["decision_metrics_json"])
        creatives = json.loads(row["creative_recommendations_json"])
        comparisons = json.loads(row["comparisons_json"])
        evidence = json.loads(row["evidence_refs_json"])

        steps.append("Parsed all five JSON fields.")

        allocated = sum(float(x["allocation_usd"]) for x in allocations)
        unallocated = float(row["unallocated_budget_usd"])
        budget = float(budgets.loc[case_id])

        if abs(allocated + unallocated - budget) <= 0.02:
            steps.append("Budget constraint passed.")
        else:
            issues.append("Budget mismatch.")

        for item in allocations:
            if float(item["allocation_usd"]) <= 0:
                issues.append("Non-positive allocation.")
            if not item.get("ad_variant_id") or not item.get("scope"):
                issues.append("Invalid allocation.")

        steps.append("Checked allocation structure.")

        for item in metrics:
            if not all(k in item for k in [
                "ad_variant_id", "scope", "primary", "secondary"
            ]):
                issues.append("Invalid decision metric.")
                continue

            if not all(k in item["primary"] for k in [
                "name", "value", "unit", "status"
            ]):
                issues.append("Invalid primary metric.")

            if not all(k in item["secondary"] for k in [
                "name", "value", "unit", "status",
                "operator", "limit", "meets_limit"
            ]):
                issues.append("Invalid secondary metric.")

        steps.append("Checked primary and secondary metrics.")

        for item in comparisons:
            if item.get("status") not in ["analyzed", "proposed"]:
                issues.append("Invalid comparison status.")

        steps.append("Checked comparison records.")

        for item in creatives:
            if not all(k in item for k in [
                "ad_variant_id", "element", "proposed_change"
            ]):
                issues.append("Invalid creative recommendation.")

        steps.append("Checked creative recommendations.")

        for item in evidence:
            if not item.get("source_id") or not item.get("detail"):
                issues.append("Invalid evidence reference.")

        steps.append("Checked evidence references.")

        if not isinstance(row["rationale"], str) or not row["rationale"].strip():
            issues.append("Missing rationale.")

        steps.append("Checked decision rationale.")

    except Exception as exc:
        issues.append(str(exc))

    verdict = "PASS" if not issues else "FAIL"

    verdicts.append(
        f"### {case_id} — {verdict}\n"
        f"- Reason: {'All validation checks passed.' if not issues else '; '.join(issues)}\n"
        f"- Steps: {' '.join(steps)}\n"
    )

passed = sum("— PASS" in x for x in verdicts)
failed = len(verdicts) - passed

report = (
    "# Evaluation Report\n\n"
    f"- Total cases: {len(verdicts)}\n"
    f"- Passed: {passed}\n"
    f"- Failed: {failed}\n\n"
    "# Per-case verdicts\n\n"
    + "\n".join(verdicts)
)

(ROOT / "code" / "evaluation" / "evaluation.md").write_text(
    report, encoding="utf-8"
)

print(f"Cases: {len(verdicts)} | Passed: {passed} | Failed: {failed}")