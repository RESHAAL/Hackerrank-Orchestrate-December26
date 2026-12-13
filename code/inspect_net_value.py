import pandas as pd

df = pd.read_csv("dataset/marketing_requests.csv")
cases = df[df["objective"] == "net_value"]

for _, row in cases.iterrows():
    print(
        row["case_id"],
        "| Campaign:", row["campaign_id"],
        "| Event:", row["success_event"],
        "| Value:", row["outcome_value_usd"],
        "| Incentive:", row["incentive_cost_usd"],
        "| Question:", row["question"]
    )