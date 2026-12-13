import math
import re


def get_contribution_terms(request, data):
    terms = {}
    question = request.get("question", "")

    pattern = (
        r"\$(\d+(?:\.\d+)?)\s+per qualifying "
        r"(?:unit|order)\s+for\s+(ad_[A-Za-z0-9_]+)"
    )

    for value, ad_id in re.findall(pattern, question, re.I):
        terms[ad_id] = float(value)

    for limit in data.get("limits", []):
        reason = limit.get("reason") or ""
        match = re.search(
            r"Contribution is \$([\d.]+) per qualifying order",
            reason,
            re.I
        )
        if match:
            terms[limit["ad_id"]] = float(match.group(1))

    return terms


def calculate_net_value(request, data, record):
    terms = get_contribution_terms(request, data)
    contribution = terms.get(record["ad_id"])

    if contribution is None:
        contribution = request.get("outcome_value_usd")

    if contribution is None:
        return None

    try:
        contribution = float(contribution)
        if not math.isfinite(contribution):
            return None
    except (TypeError, ValueError):
        return None

    incentive = request.get("incentive_cost_usd", 0)

    try:
        incentive = float(incentive) if incentive is not None else 0
        if not math.isfinite(incentive):
            incentive = 0
    except (TypeError, ValueError):
        incentive = 0

    return contribution - incentive


def reservation_value(request, data, performance):
    budget = float(request["budget_usd"])
    terms = get_contribution_terms(request, data)

    candidates = []

    for record in performance:
        if record.get("eligible") != 1:
            continue

        if record.get("meets_limit") is not True:
            continue

        if record.get("outcomes") is None:
            continue

        if record.get("spend_usd", 0) <= 0:
            continue

        contribution = terms.get(record["ad_id"])
        if contribution is None:
            continue

        incentive = request.get("incentive_cost_usd", 0)
        incentive = float(incentive) if incentive is not None else 0

        projected = math.floor(
            budget * record["outcomes"] / record["spend_usd"]
        )

        net = projected * (contribution - incentive) - budget

        candidates.append({
            "record": record,
            "projected_outcomes": projected,
            "contribution_per_outcome": contribution,
            "incentive_per_outcome": incentive,
            "net_value": net
        })

    if not candidates:
        return [], round(budget, 2), []

    candidates.sort(
        key=lambda x: x["net_value"],
        reverse=True
    )

    best = candidates[0]

    if best["net_value"] <= 0:
        return [], round(budget, 2), candidates

    record = best["record"]

    allocation = [{
        "ad_variant_id": record["ad_id"],
        "scope": {"scope_id": record["scope_id"]},
        "allocation_usd": round(budget, 2)
    }]

    return allocation, 0.0, candidates