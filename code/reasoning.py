def make_evidence_refs(data):
    refs = []
    seen = set()

    tables = [
        ("deliveries", "delivery_id",
         lambda r: f"Ad {r.get('ad_id')} delivered in scope {r.get('scope_id')}; spend ${r.get('spend_usd')}."),
        ("outcomes", "report_id",
         lambda r: f"{r.get('event')}: {r.get('count')} outcomes; settles {r.get('settles_on')}."),
        ("secondary", "report_id",
         lambda r: f"{r.get('metric')}: {r.get('numerator')}/{r.get('denominator')}; settles {r.get('settles_on')}."),
        ("limits", "limit_id",
         lambda r: f"Ad {r.get('ad_id')} scope {r.get('scope_id')} spend limit ${r.get('max_spend_usd')}."),
        ("ab_tests", "comparison_id",
         lambda r: f"Changed: {r.get('changed_element')}; held fixed: {r.get('held_fixed')}."),
        ("video_segments", "segment_report_id",
         lambda r: f"Video segment {r.get('segment_start_ms')}-{r.get('segment_end_ms')}ms; CTA clicks {r.get('cta_clicks')}.")
    ]

    for table, id_field, detail_fn in tables:
        for row in data.get(table, []):
            source_id = row.get(id_field)

            if not source_id:
                continue

            key = (table, source_id)

            if key in seen:
                continue

            seen.add(key)
            refs.append({
                "source_id": source_id,
                "detail": detail_fn(row)
            })

    return refs


def make_decision_metrics(performance, request):
    metrics = []

    for row in performance:
        primary_unit = (
            "USD"
            if request["objective"] == "cost_per_outcome"
            else "count"
        )

        metrics.append({
            "ad_variant_id": row["ad_id"],
            "scope": {"scope_id": row["scope_id"]},
            "primary": {
                "name": request["objective"],
                "value": row["primary_value"],
                "unit": primary_unit,
                "status": row["primary_status"]
            },
            "secondary": {
                "name": request["secondary_metric"],
                "value": row["secondary_value"],
                "unit": "percent",
                "status": row["secondary_status"],
                "operator": request["secondary_operator"],
                "limit": request["secondary_limit_pct"],
                "meets_limit": row["meets_limit"]
            }
        })

    return metrics


def make_comparisons(data):
    grouped = {}

    for row in data.get("ab_tests", []):
        comparison_id = row.get("comparison_id")

        if comparison_id:
            grouped.setdefault(comparison_id, []).append(row)

    comparisons = []

    for comparison_id, rows in grouped.items():
        arms = []
        deliveries = []

        for row in rows:
            arm_id = row.get("arm_id")
            delivery_id = row.get("delivery_id")

            if arm_id and arm_id not in arms:
                arms.append(arm_id)

            if delivery_id:
                deliveries.append(delivery_id)

        varied = rows[0].get("changed_element")
        held_fixed = rows[0].get("held_fixed")

        comparisons.append({
            "status": "analyzed",
            "comparison_id": comparison_id,
            "arms": arms,
            "varied": [str(varied)] if varied else [],
            "held_fixed": [str(held_fixed)] if held_fixed else [],
            "finding": (
                "Recorded test arms: "
                + ", ".join(arms)
                + ". Deliveries: "
                + ", ".join(deliveries)
                + ". Arm-level results require matching settled "
                  "delivery and outcome evidence."
            )
        })

    return comparisons


def make_creative_recommendations(data):
    delivery_ads = {
        row["delivery_id"]: row["ad_id"]
        for row in data.get("deliveries", [])
    }

    recommendations = []

    for row in data.get("video_segments", []):
        start = row.get("segment_start_ms")
        end = row.get("segment_end_ms")
        clicks = row.get("cta_clicks") or 0
        starts = row.get("playbacks_at_start") or 0
        ends = row.get("playbacks_at_end") or 0

        if start is None or end is None or starts <= 0:
            continue

        recommendations.append({
            "ad_variant_id": delivery_ads.get(row.get("delivery_id")),
            "element": "video segment",
            "proposed_change": (
                f"Test the {start / 1000:.1f}s-{end / 1000:.1f}s "
                "segment as an opening or CTA placement."
            ),
            "reference": f"{start}ms-{end}ms"
        })

    return recommendations


def make_rationale(request, allocations, unallocated):
    if not allocations:
        return (
            "No allocation supported by confirmed evidence, eligibility, "
            "and secondary-constraint checks. "
            f"${unallocated:.2f} remains unallocated."
        )

    return (
        f"Objective: {request.get('objective')}. "
        f"{len(allocations)} allocation(s) selected using historical "
        "delivery evidence, eligibility, secondary constraints, and "
        f"available spend limits. ${unallocated:.2f} remains unallocated."
    )