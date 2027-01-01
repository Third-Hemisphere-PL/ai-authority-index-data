"""Load one edition with Python alone, and print its five highest CRISP™ scores. python3 quickstart.py payments"""
import csv, io, sys, urllib.request

RAW = "https://raw.githubusercontent.com/Third-Hemisphere-PL/ai-authority-index-data/main/editions"
market = sys.argv[1] if len(sys.argv) > 1 else "supermarkets"

with urllib.request.urlopen(f"{RAW}/{market}/edition-1/results.csv") as answer:
    companies = list(csv.DictReader(io.TextIOWrapper(answer, "utf-8-sig")))

# An empty score means too few answers named the company to score it. It is not a zero.
scored = sorted((c for c in companies if c["crisp_score"]), key=lambda c: -int(c["crisp_score"]))
for c in scored[:5]:
    print(c["crisp_score"], c["company"], f"({c['star_chart_cell']})")
print(f"Source: {companies[0].get('credit') or 'Third Hemisphere, AI Authority Index™'}")
