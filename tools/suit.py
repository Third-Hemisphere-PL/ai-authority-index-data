#!/usr/bin/env python3
"""Suit each section's listing to the people who use each site.

    python3 tools/suit.py <sections|all>

Run it after the section's files and listing words are in place. It adds:

Kaggle        tags, the data's source, and a starter notebook (listings/<section>/notebook.ipynb).
Hugging Face  loading code for every table on the card.
GitHub        datapackage.json and codebook.csv beside the data, so a tool can read what each column means.
Researchers   the same codebook, and the method and its limits, for Zenodo and Harvard Dataverse.

Every word about a column comes from the listing that is already there. No
figure is written here: the notebook works each one out from the files.
Standard library only. Running it twice changes nothing.
"""
import csv, hashlib, io, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://thirdhemisphere.agency"
RAW = "https://raw.githubusercontent.com/Third-Hemisphere-PL/ai-authority-index-data/main"
DATA = ["results.csv", "topics.csv", "topics-by-engine.csv", "topics-by-source.csv", "quotable-findings.csv"]
CONFIG = {"results.csv": "default", **{n: n[:-4] for n in DATA[1:]}}
# Kaggle keeps its own list of tags. One it doesn't know is left off.
TAGS = {"*": ["artificial intelligence", "business", "marketing", "australia"],
        "supermarkets": ["retail and shopping", "food"], "business-banking": ["banking", "finance"], "consumer-banking": ["banking", "finance"],
        "payments": ["banking", "finance"], "home-loans": ["banking", "finance"], "personal-lending": ["lending", "finance"],
        "superannuation": ["investing", "finance"], "private-health-insurance": ["insurance", "health"], "digital-health": ["health", "software"],
        "aged-care-and-home-care": ["health"], "higher-education": ["education", "universities and colleges"],
        "cyber-security-services": ["computer science", "software"], "cyber-security-software": ["computer science", "software"],
        "construction-software": ["software", "housing"], "property-development": ["real estate", "housing"], "property-valuation": ["real estate", "housing"],
        "automotive": ["automobiles and vehicles"], "hydrogen": ["energy"], "solar-and-batteries": ["energy", "renewable energy"]}

# The question each notebook answers: its title on Kaggle, which allows 50 letters.
ASKS = {"supermarkets": "supermarkets", "business-banking": "business banks", "consumer-banking": "banks", "payments": "payments companies", "home-loans": "home lenders",
        "personal-lending": "personal lenders", "superannuation": "super funds", "private-health-insurance": "private health insurers", "digital-health": "digital health companies",
        "aged-care-and-home-care": "home care providers", "higher-education": "universities", "cyber-security-services": "cyber security firms",
        "cyber-security-software": "cyber security software", "construction-software": "construction software", "property-development": "property developers",
        "property-valuation": "property valuers", "automotive": "car brands and dealers", "hydrogen": "hydrogen companies", "solar-and-batteries": "solar companies"}


def rows(b): return list(csv.DictReader(io.StringIO(b.decode("utf-8-sig"))))


def columns(meta):
    """Each file's columns and what they mean, as the Kaggle listing already says them."""
    return {r["path"]: (r.get("description", ""), r["schema"]["fields"]) for r in meta["resources"]}


def datapackage(key, s, meta, first):
    cols = columns(meta)
    return {
        "$schema": "https://datapackage.org/profiles/2.0/datapackage.json",
        "name": f"ai-authority-index-{key}-edition-1", "title": f"AI Authority Index™: {first['market']}, {first['edition']} (results)",
        "homepage": first["source_url"].split("?")[0], "version": first["updated"] or first["published"],
        **({"id": first["doi"]} if first.get("doi") else {}),
        "licenses": [{"name": "CC-BY-4.0", "title": "Creative Commons Attribution 4.0 International", "path": "https://creativecommons.org/licenses/by/4.0/"}],
        "contributors": [{"title": "Third Hemisphere", "path": SITE + "/", "roles": ["publisher"]}, {"title": "Jeremy Liddle", "path": SITE + "/ai-authority-index/author", "roles": ["author"]}],
        "resources": [{
            "name": n[:-4], "path": n, "type": "table", "format": "csv", "mediatype": "text/csv", "encoding": "utf-8", "description": cols[n][0],
            "schema": {"fields": [{"name": f["name"], "type": "date" if f["name"] in ("published", "updated") else f.get("type", "string"), "description": f.get("description", "")} for f in cols[n][1]], "missingValues": [""]},
        } for n in DATA],
    }


def codebook(meta):
    out = io.StringIO(); w = csv.writer(out); w.writerow(["file", "column", "type", "what_it_means"])
    for n, (_, fields) in columns(meta).items():
        for f in fields: w.writerow([n, f["name"], "date" if f["name"] in ("published", "updated") else f.get("type", "string"), f.get("description", "")])
    return out.getvalue()


def load_it(repo, first):
    """The loading code for the Hugging Face card."""
    return f"""## Load it

Each table is its own configuration. Load the company scores, then any topic table by name:

```python
from datasets import load_dataset

repo = "{repo}"
companies = load_dataset(repo, split="train")
topics = load_dataset(repo, "topics", split="train")
engines = load_dataset(repo, "topics-by-engine", split="train")
websites = load_dataset(repo, "topics-by-source", split="train")
findings = load_dataset(repo, "quotable-findings", split="train")

# The companies with a CRISP™ score, highest first
scored = companies.filter(lambda row: row["crisp_score"] is not None).sort("crisp_score", reverse=True)
print(scored.select_columns(["company", "star_chart_cell", "crisp_score", "reputation", "named_percent"]).to_pandas())

# The credit to print beside anything you use
print(companies[0]["credit"], companies[0]["source_url"])
```

With pandas alone:

```python
import pandas as pd

companies = pd.read_csv("hf://datasets/{repo}/results.csv")
```

To let an AI agent read the live Index instead, point it at the MCP server: {SITE}/mcp

"""


def method(first):
    return f"""## Method and limits

- **What was asked.** Each edition puts one Australian market's own buyer questions to ChatGPT, Claude, Copilot, Gemini, and Perplexity. No question names a company, so every company in the data was brought up by an engine.
- **What was counted.** A company is counted once for each answer that names it. `named_percent` is that count over every answer the edition read.
- **Who is scored.** Only a company named in 30 or more answers carries a CRISP™ score. An empty score means too few answers to score, and never zero.
- **Small counts.** Some topics have few answers. Report `answers` beside any percentage, and avoid comparing topics on a handful of answers.
- **Overlap.** One answer can count on more than one topic, so topic counts must not be added together.
- **Time.** AI answers change over time, and from one asking to the next. An edition describes the answers it read, up to the date in `published` or `updated`, and does not predict later ones.
- **Scope.** The data describes what AI engines said about companies. It does not measure the companies' own quality, size, or conduct, and it does not explain why an engine answered as it did.
- **Who made it.** Third Hemisphere, a public relations and marketing agency, designs, collects, and publishes the Index. Its clients are measured on the same instrument as every other company.

The column definitions are in `codebook.csv`. The full method: {SITE}/crisp-methodology

"""


def put(text, block, before):
    """Put a block in front of a heading once, replacing an earlier copy of it."""
    head = block.split("\n", 1)[0]
    text = re.sub(re.escape(head) + r"\n.*?(?=^## )", "", text, flags=re.S | re.M) if head in text else text
    if text.count(f"\n{before}\n") != 1: raise SystemExit(f"{before!r} is not in the listing exactly once")
    return text.replace(f"\n{before}\n", f"\n{block}{before}\n", 1)


def notebook(key, s, first):
    """A Kaggle starter notebook. It reads the files beside it and prints no figure it has not worked out."""
    market = first["market"]; page = first["source_url"].split("?")[0]; slug = s["kaggle"].split("/")[1]
    cite = f"{first['credit']}. {first.get('doi') or page}"
    md = lambda t: {"cell_type": "markdown", "metadata": {}, "source": t.strip("\n").splitlines(True)}
    code = lambda t: {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t.strip("\n").splitlines(True)}
    cells = [
        md(f"""
# {s["notebook"]}?

When buyers ask for help without naming a company, which ones do AI engines bring up, and do they recommend them? This dataset, from the AI Authority Index™, holds the results for {market.lower()} in Australia, counted from the answers of ChatGPT, Claude, Copilot, Gemini, and Perplexity.

This notebook loads the five files, draws the Star Chart, and compares the engines topic by topic. Copy it and change anything.

**Credit:** the data is CC BY 4.0. Print this beside anything you use: {cite}

The edition, with what each reading means: {page}
"""),
        code(f"""
import pathlib
import matplotlib.pyplot as plt
import pandas as pd

found = sorted(pathlib.Path("/kaggle/input").rglob("topics-by-engine.csv")) if pathlib.Path("/kaggle/input").exists() else []
folder = f"{{found[0].parent}}" if found else "{RAW}/{s['folder']}"
read = lambda name: pd.read_csv(f"{{folder}}/{{name}}")

companies, topics, engines, websites, findings = map(read, ["results.csv", "topics.csv", "topics-by-engine.csv", "topics-by-source.csv", "quotable-findings.csv"])
credit = f"Source: {{companies.credit[0]}}"
print(f"{{len(companies)}} companies, {{len(topics)}} topics, {{engines.engine.nunique()}} engines")
companies.head()
"""),
        md("""
## The Leaderboard

Companies named in 30 or more answers carry a CRISP™ score. An empty score means the engines named the company too rarely to score it. It is not a zero.
"""),
        code("""
scored = companies.dropna(subset=["crisp_score"]).sort_values("crisp_score", ascending=False)
scored[["company", "star_chart_cell", "crisp_score", "consensus", "reputation", "influence", "source", "presence", "named_percent"]].reset_index(drop=True)
"""),
        md("""
## The Star Chart

How often the engines name a company runs across. How they speak of it runs up. A company can be named often and still be spoken of poorly, which one overall score would hide.
"""),
        code("""
fig, ax = plt.subplots(figsize=(11, 7))
for cell, group in scored.groupby("star_chart_cell"):
    ax.scatter(group.named_percent, group.reputation, label=f"{cell} ({len(group)})", s=60)
for row in scored.nlargest(12, "named_percent").itertuples():
    ax.annotate(row.company, (row.named_percent, row.reputation), xytext=(6, 4), textcoords="offset points", fontsize=9)
ax.axhline(50, color="grey", linewidth=0.8, linestyle="--")
ax.set(xlabel="Named in this percentage of answers", ylabel="Reputation, out of 100", title="Star Chart: how often AI engines name each company, and how they speak of it")
ax.legend(title="Star Chart cell", loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8)
fig.text(0.01, 0.01, credit, fontsize=8)
plt.tight_layout(rect=(0, 0.03, 1, 1))
plt.show()
"""),
        md("""
## Do the engines agree?

Each square is the average number of companies an engine named in an answer on that topic. Read each one beside its `answers` count, because some topics have only a few answers.
"""),
        code("""
choose = engines[engines.question_side == "what to choose"]
grid = choose.pivot_table(index="topic", columns="engine", values="companies_named_per_answer")
fig, ax = plt.subplots(figsize=(9, max(4, 0.4 * len(grid))))
image = ax.imshow(grid, aspect="auto", cmap="Greens")
ax.set_xticks(range(len(grid.columns)), grid.columns)
ax.set_yticks(range(len(grid.index)), grid.index)
for y in range(len(grid.index)):
    for x in range(len(grid.columns)):
        value = grid.iloc[y, x]
        if pd.notna(value):
            ax.text(x, y, f"{value:.1f}", ha="center", va="center", fontsize=8, color="white" if value > grid.max().max() * 0.6 else "black")
ax.set_title("Companies named in an answer, on average")
fig.text(0.01, 0.005, credit, fontsize=8)
plt.tight_layout(rect=(0, 0.03, 1, 1))
plt.show()
"""),
        md("""
## Where the answers come from

The comparison sites, media outlets, and public bodies cited on the most topics.
"""),
        code("""
(websites.groupby(["website", "website_kind"])
    .agg(topics=("topic", "nunique"), highest_percent_on_a_topic=("cited_percent", "max"))
    .sort_values(["topics", "highest_percent_on_a_topic"], ascending=False).head(15).reset_index())
"""),
        md("""
## A finding you can quote

Every topic has one sentence, ready to paste with its credit.
"""),
        code("""
for line in findings[findings.question_side == "what to choose"].quote_with_credit.head(5):
    print(line, end="\\n\\n")
"""),
        md(f"""
## Ideas to try next

- On which topics does one engine name far more companies than the others?
- Does a high Source score go with a high Influence score?
- Join this market to another: every Index uses the same columns. They are all listed at {SITE}/ai-authority-index/data

These are results only. They describe what AI engines said, not why, and a low reading passes no judgement on a company. Don't add topics together, because one answer can count on more than one.

**Cite as:** {cite}
"""),
    ]
    for n, c in enumerate(cells): c["id"] = f"cell-{n}"
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}


def suit(key, s):
    edition, words = ROOT / s["folder"], ROOT / "listings" / key
    first = rows((edition / "results.csv").read_bytes())[0]
    meta = json.loads((words / "kaggle.json").read_text("utf-8"))
    for n, (_, fields) in columns(meta).items():
        have = list(rows((edition / n).read_bytes())[0])
        if [f["name"] for f in fields] != have: raise SystemExit(f"{key}: {n} has the columns {have}, which the listing does not describe")
    s["notebook"] = f"Which {ASKS[key]} do AI engines name"
    page = first["source_url"].split("?")[0]
    meta["keywords"] = TAGS["*"] + TAGS.get(key, [])
    meta["userSpecifiedSources"] = f"Answers from ChatGPT, Claude, Copilot, Gemini, and Perplexity to questions buyers ask, collected and read by Third Hemisphere. How it is measured: {SITE}/crisp-methodology. The edition: {page}"
    save = lambda p, t: p.write_text(t, "utf-8")
    save(words / "kaggle.json", json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
    save(words / "notebook.ipynb", json.dumps(notebook(key, s, first), ensure_ascii=False, indent=1) + "\n")
    save(words / "huggingface.md", put((words / "huggingface.md").read_text("utf-8"), load_it(s["huggingface"], first), "## Always current: the live data"))
    save(words / "README.md", put((words / "README.md").read_text("utf-8"), method(first), "## Always current: the live data"))
    save(edition / "datapackage.json", json.dumps(datapackage(key, s, meta, first), ensure_ascii=False, indent=2) + "\n")
    (edition / "codebook.csv").write_bytes(codebook(meta).encode("utf-8"))


def seal():
    """SHA256SUMS is what every public file must be."""
    paths = sorted({p for g in ("editions/**/*.csv", "editions/**/*.json", "editions/**/README.md", "listings/**/*.*", "all-markets/*") for p in ROOT.glob(g) if p.is_file()})
    (ROOT / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}\n" for p in paths))


def main(argv):
    if len(argv) != 1: raise SystemExit(__doc__)
    known = json.loads((ROOT / "tools/sites.json").read_text())
    ready = [k for k in known if (ROOT / "listings" / k / "kaggle.json").exists()]
    keys = ready if argv[0] == "all" else [k.strip() for k in argv[0].split(",") if k.strip()]
    wrong = [k for k in keys if k not in ready]
    if wrong: raise SystemExit(f"Not a section with listing words: {wrong}")
    for k in keys: suit(k, known[k]); print(k, "suited")
    (ROOT / "tools/sites.json").write_text(json.dumps(known, indent=1, ensure_ascii=False) + "\n")
    seal()


if __name__ == "__main__": main(sys.argv[1:])
