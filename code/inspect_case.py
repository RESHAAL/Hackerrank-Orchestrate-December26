import sys, json
sys.path.insert(0, "code")
from tools import MarketingTools

t = MarketingTools()
d = t.retrieve_case("case_01")

for delivery in d["deliveries"]:
    did = delivery["delivery_id"]
    print("\nDELIVERY:", json.dumps(delivery, indent=2))
    print("OUTCOMES:", [x for x in d["outcomes"] if x["delivery_id"] == did])
    print("SECONDARY:", [x for x in d["secondary"] if x["delivery_id"] == did])
    print("LIMITS:", [x for x in d["limits"] if x["scope_id"] == delivery["scope_id"] and x["ad_id"] == delivery["ad_id"]])

print("\nAB TESTS:")
print(json.dumps(d["ab_tests"], indent=2))

print("\nVIDEO:")
print(json.dumps(d["video_segments"], indent=2))

t.close()
