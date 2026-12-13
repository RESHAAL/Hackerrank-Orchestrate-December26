from tools import MarketingTools

tools = MarketingTools()

for case_id in ["case_59", "case_145", "case_245", "case_67"]:
    d = tools.retrieve_case(case_id)

    print("\n==========", case_id, "==========")
    print("QUESTION:", d["request"]["question"])
    print("BRIEF:", (d["brief"]["content"][:1200] if d["brief"] else "Not found"))

    print("\nADS:")
    for a in d["ads"]:
        print(a["ad_id"], "|", a["ad_copy"], "| CTA:", a["cta"])

    print("\nDELIVERIES:")
    for x in d["deliveries"]:
        print(
            x["delivery_id"], x["ad_id"], x["scope_id"],
            "| spend:", x["spend_usd"],
            "| region:", x.get("region"),
            "| eligible:", x.get("eligible"),
            "| cap:", x.get("max_spend_usd")
        )

    print("\nOUTCOMES:")
    for x in d["outcomes"]:
        print(x["report_id"], x["delivery_id"], x["event"],
              x["count"], x["reported_on"], x["settles_on"])

    print("\nSECONDARY:")
    for x in d["secondary"]:
        print(x["report_id"], x["delivery_id"], x["metric"],
              x["numerator"], x["denominator"], x["reported_on"],
              x["settles_on"])

    print("\nLIMITS:")
    for x in d["limits"]:
        print(x)

tools.close()