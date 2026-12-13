import pandas as pd

d = pd.read_csv("dataset/marketing_requests.csv")

for col in ["objective", "success_event", "secondary_metric", "secondary_operator"]:
    print("\n", col.upper())
    print(d[col].value_counts(dropna=False).to_string())

print("\nSAMPLE QUESTIONS:")
for _, r in d.drop_duplicates("campaign_id").iterrows():
    print(r["case_id"], "|", r["question"][:250])
