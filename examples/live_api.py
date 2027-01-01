"""Read one edition as it stands today from the live API. No key is needed. python3 live_api.py payments"""
import json, sys, urllib.request

market = sys.argv[1] if len(sys.argv) > 1 else "supermarkets"
url = f"https://thirdhemisphere.agency/api/public/v1/editions/{market}/results"
with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ai-authority-index-example"})) as answer:
    body = json.load(answer)

print(body["data"]["edition_label"], "updated", body["updated_at"][:10])
for row in body["data"]["rows"][:5]:
    print(row["company"], row["star_chart_cell"], row["crisp_score"])
print("Cite as:", body["citation"])
