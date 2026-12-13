from net_value import get_contribution_terms, reservation_value


def compare_values(value, operator, limit):
    if value is None or limit is None:
        return None
    if operator == "<=":
        return value <= limit
    if operator == ">=":
        return value >= limit
    if operator == "<":
        return value < limit
    if operator == ">":
        return value > limit
    return None


def latest_reports(rows):
    latest = {}
    for row in rows:
        key = (row["delivery_id"], row.get("event", row.get("metric")))
        old = latest.get(key)
        if old is None or str(row.get("reported_on", "")) > str(old.get("reported_on", "")):
            latest[key] = row
    return latest


def build_performance(data):
    request = data["request"]
    cutoff = request["as_of"]
    success_event = request["success_event"]
    secondary_metric = request["secondary_metric"]
    objective = request["objective"]

    outcome_rows = [
        r for r in data["outcomes"]
        if r["event"] == success_event
        and (r.get("settles_on") is None or r["settles_on"] <= cutoff)
    ]
    outcome_latest = latest_reports(outcome_rows)

    secondary_rows = [
        r for r in data["secondary"]
        if r["metric"] == secondary_metric
        and (r.get("settles_on") is None or r["settles_on"] <= cutoff)
        and r["numerator"] is not None
        and r["denominator"] not in (None, 0)
    ]
    secondary_latest = latest_reports(secondary_rows)

    records = []

    for delivery in data["deliveries"]:
        did = delivery["delivery_id"]
        outcome = outcome_latest.get((did, success_event))
        secondary = secondary_latest.get((did, secondary_metric))

        count = outcome["count"] if outcome else None
        spend = float(delivery["spend_usd"] or 0)

        if secondary:
            secondary_value = (
                float(secondary["numerator"])
                / float(secondary["denominator"])
                * 100
            )
            secondary_status = "confirmed"
        else:
            pending = any(
                r["delivery_id"] == did and r["metric"] == secondary_metric
                for r in data["secondary"]
            )
            secondary_value = None
            secondary_status = "pending" if pending else "unavailable"

        if count is None:
            primary_value = None
        elif objective == "cost_per_outcome":
            primary_value = spend / count if count > 0 else None
        elif objective == "max_confirmed_outcomes":
            primary_value = float(count)
        else:
            primary_value = None

        records.append({
            "ad_id": delivery["ad_id"],
            "scope_id": delivery["scope_id"],
            "delivery_id": did,
            "spend_usd": spend,
            "outcomes": count,
            "primary_value": primary_value,
            "primary_status": "confirmed" if count is not None else "unavailable",
            "secondary_value": secondary_value,
            "secondary_status": secondary_status,
            "meets_limit": compare_values(
                secondary_value,
                request["secondary_operator"],
                request["secondary_limit_pct"]
            ),
            "eligible": delivery.get("eligible"),
            "scope_cap": delivery.get("max_spend_usd"),
            "region": delivery.get("region"),
            "platform": delivery.get("platform")
        })

    return records


def optimize_budget(data, performance):
    request = data["request"]
    remaining = float(request["budget_usd"])
    objective = request["objective"]

    limits = {}
    for row in data["limits"]:
        key = (row["ad_id"], row["scope_id"])
        old = limits.get(key)
        if old is None or str(row.get("reported_on", "")) > str(old.get("reported_on", "")):
            limits[key] = row

    if objective == "net_value":
        question = request.get("question", "").lower()

        if "full-budget alternatives" in question:
            allocations, unallocated, _ = reservation_value(
                request, data, performance
            )
            return allocations, unallocated

        terms = get_contribution_terms(request, data)
        candidates = []

        for record in performance:
            if record["eligible"] != 1:
                continue
            if record["outcomes"] is None or record["spend_usd"] <= 0:
                continue
            if record["meets_limit"] is not True:
                continue

            contribution = terms.get(record["ad_id"])
            if contribution is None:
                contribution = request.get("outcome_value_usd")

            if contribution is None:
                continue

            try:
                contribution = float(contribution)
            except (TypeError, ValueError):
                continue

            incentive = request.get("incentive_cost_usd", 0)
            try:
                incentive = float(incentive) if incentive is not None else 0
            except (TypeError, ValueError):
                incentive = 0

            net_per_dollar = (
                (contribution - incentive)
                * record["outcomes"] / record["spend_usd"]
                - 1
            )

            if net_per_dollar <= 0:
                continue

            capacity = float(record["scope_cap"] or 0)
            ad_limit = limits.get((record["ad_id"], record["scope_id"]))

            if ad_limit and ad_limit.get("max_spend_usd") is not None:
                capacity = min(capacity, float(ad_limit["max_spend_usd"]))

            if capacity > 0:
                candidates.append((record, capacity, net_per_dollar))

        candidates.sort(key=lambda x: x[2], reverse=True)

        allocations = []
        for record, capacity, _ in candidates:
            amount = min(remaining, capacity)
            if amount <= 0:
                break

            allocations.append({
                "ad_variant_id": record["ad_id"],
                "scope": {"scope_id": record["scope_id"]},
                "allocation_usd": round(amount, 2)
            })
            remaining -= amount

        return allocations, round(max(0, remaining), 2)

    candidates = []

    for record in performance:
        if record["eligible"] != 1:
            continue
        if record["primary_value"] is None:
            continue
        if record["meets_limit"] is not True:
            continue
        if record["scope_cap"] is None:
            continue

        capacity = float(record["scope_cap"])
        ad_limit = limits.get((record["ad_id"], record["scope_id"]))

        if ad_limit and ad_limit.get("max_spend_usd") is not None:
            capacity = min(capacity, float(ad_limit["max_spend_usd"]))

        if capacity > 0:
            candidates.append((record, capacity))

    if objective == "cost_per_outcome":
        candidates.sort(key=lambda x: x[0]["primary_value"])
    elif objective == "max_confirmed_outcomes":
        candidates.sort(key=lambda x: x[0]["primary_value"], reverse=True)

    allocations = []

    for record, capacity in candidates:
        amount = min(remaining, capacity)
        if amount <= 0:
            break

        allocations.append({
            "ad_variant_id": record["ad_id"],
            "scope": {"scope_id": record["scope_id"]},
            "allocation_usd": round(amount, 2)
        })
        remaining -= amount

    return allocations, round(max(0, remaining), 2)