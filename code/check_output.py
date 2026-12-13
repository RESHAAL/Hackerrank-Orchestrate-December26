import pandas as pd
import json

requests = pd.read_csv("dataset/marketing_requests.csv").set_index("case_id")
output = pd.read_csv("output.csv")

errors = []

for _, row in output.iterrows():
    allocations = json.loads(row["allocations_json"])
    allocated = sum(float(x["allocation_usd"]) for x in allocations)
    unallocated = float(row["unallocated_budget_usd"])
    budget = float(requests.loc[row["case_id"], "budget_usd"])

    if abs(allocated + unallocated - budget) > 0.02:
        errors.append(row["case_id"])

print("Budget mismatches:", len(errors))
print("Examples:", errors[:10])