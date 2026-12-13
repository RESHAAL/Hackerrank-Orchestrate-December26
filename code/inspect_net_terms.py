from tools import MarketingTools
import pandas as pd

tools = MarketingTools()
requests = pd.read_csv("dataset/marketing_requests.csv")
cases = requests[requests["objective"] == "net_value"]

for _, request in cases.iterrows():
    data = tools.retrieve_case(request["case_id"])

    print("\n", request["case_id"], "|", request["campaign_id"])
    print("AS OF:", request["as_of"], "| BUDGET:", request["budget_usd"])
    print("VALUE:", request["outcome_value_usd"], "| INCENTIVE:", request["incentive_cost_usd"])
    print("QUESTION:", request["question"][:220])

    for limit in data["limits"]:
        print(
            "FINANCE:", limit["ad_id"],
            "| CAP:", limit["max_spend_usd"],
            "| TERMS:", limit["reason"]
        )

tools.close()