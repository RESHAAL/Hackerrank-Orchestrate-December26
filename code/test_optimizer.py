import sys
sys.path.insert(0, "code")

from tools import MarketingTools
from optimizer import build_performance, optimize_budget

t = MarketingTools()
data = t.retrieve_case("case_01")

performance = build_performance(data)
allocations, remaining = optimize_budget(data, performance)

print("PERFORMANCE:")
for x in performance:
    print(x)

print("\nALLOCATIONS:", allocations)
print("UNALLOCATED:", remaining)

t.close()
