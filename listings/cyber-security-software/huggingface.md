---
license: cc-by-4.0
pretty_name: "AI Authority Index™: Cyber Security Software, Edition 1 (results)"
language:
- en
tags:
- ai-authority-index
- ai-visibility
- ai-seo
- generative-engine-optimisation
- ai-search
- crisp
- generative-engines
- cyber-security-software
size_categories:
- n<1K
configs:
- config_name: default
  data_files: results.csv
- config_name: topics
  data_files: topics.csv
- config_name: topics-by-engine
  data_files: topics-by-engine.csv
- config_name: topics-by-source
  data_files: topics-by-source.csv
- config_name: quotable-findings
  data_files: quotable-findings.csv
---

# AI Authority Index™: Cyber Security Software, Edition 1 (results)

The published results of Third Hemisphere's AI Authority Index™ for cyber security software, Edition 1, published on 9 November 2026 and updated on 31 December 2026. Each row is a company the edition names: every company on its Leaderboard, with the Star Chart cell it sits in, its CRISP™ score, and the readings the edition page prints for it, and every company Under the Radar, with the answers that named it. All are read from 829 AI answers from ChatGPT, Claude, Copilot, Gemini, and Perplexity. The full edition, with what each cell means, is at https://thirdhemisphere.agency/ai-authority-index/cyber-security-software.

Every row names its market, edition, and date, and carries the credit to print. The live edition and its documentation are at https://thirdhemisphere.agency/ai-authority-index/cyber-security-software.

## The edition

- Edition: Edition 1
- Market: Cyber Security Software
- Published: 9 November 2026
- Updated: 31 December 2026
- Publisher: Third Hemisphere
- The edition page: https://thirdhemisphere.agency/ai-authority-index/cyber-security-software

## The files

`results.csv` holds one row for every company the edition names, in the order the edition page lists them: first the companies the Star Chart places, cell by cell, those scored on all five factors first, then every company Under the Radar, most named first. An empty value means the edition prints none for that company.

- `company`: The company's name, as the edition page prints it.
- `star_chart_cell`: The Star Chart cell the edition places the company in; empty for a company Under the Radar the Star Chart does not place.
- `group`: "leaderboard" for a company on the Leaderboard: named in enough answers to be scored on all five factors, with a CRISP™ score. "under_the_radar" for a company the engines named too rarely to score, listed with the answers that named it and no CRISP™ score.
- `crisp_score`: The CRISP™ score out of 100, printed only for a company scored on all five factors; empty otherwise.
- `consensus`: Consensus, out of 100, where the edition prints it.
- `reputation`: Reputation, out of 100.
- `influence`: Influence, out of 100, printed only for a company scored on all five factors.
- `source`: Source, out of 100, printed only for a company scored on all five factors.
- `presence`: Presence, out of 100.
- `named_in_answers`: How many of the edition's AI answers named the company.
- `named_percent`: The same out of every answer the edition read.
- `company_page`: The company's own page on the AI Authority Index™; empty where it has none.
- `market`: The market the edition measured.
- `edition`: The edition.
- `published`: The day the edition was published, in Sydney.
- `updated`: The day it was last updated, in Sydney; empty when it has not been.
- `credit`: The credit to print beside any figure you use.
- `source_url`: The page to link the credit to.
- `doi`: The dataset's DOI link, for an academic citation; empty until the edition has one.
- `licence`: The licence the data is under.

The topic files say what the answers did on each of the edition's 30 topics: the products, what buyers look for, who is buying, the buying steps, and what buyers worry about.

- `topics.csv`: What the answers did on each topic, and the company they named most.
- `topics-by-engine.csv`: The same counts for each AI engine.
- `topics-by-source.csv`: The comparison sites, media, and public bodies cited on each topic.
- `quotable-findings.csv`: One sentence for each topic, with its credit and link.

Their columns:

- `topic_group`: The kind of topic: a product, what buyers look for, who is buying, what buyers worry about, or a buying step.
- `topic`: The topic the questions were about.
- `question_side`: "what to choose", or "what to avoid" on a topic buyers worry about.
- `engine`: In topics-by-engine.csv, the AI engine.
- `website`: In topics-by-source.csv, a comparison site, media outlet, or public body the answers cited. Any other website is left out.
- `website_kind`: In topics-by-source.csv, whether the website is a public body's, or a comparison, review, or media site.
- `cited_in_answers`: In topics-by-source.csv, how many answers on the topic cited the website.
- `cited_percent`: The same out of every answer on the topic.
- `answers`: How many answers were read on the topic. Read every percentage beside it: on ten answers, one answer is 10 percent.
- `answers_naming_a_company`: How many of them named at least one company the edition lists.
- `answers_naming_a_company_percent`: The same out of every answer on the topic.
- `answers_recommending_a_company`: How many recommended at least one. Empty on what buyers worry about, where being named is no recommendation.
- `companies_named`: How many different companies they named.
- `companies_named_per_answer`: Companies named in an answer, on average, counting answers that named none.
- `most_named_company`: The company named in the most answers on the topic, or every company level on that count. Empty on what buyers worry about, where no company is named, and on an edition last updated before 31 December 2026.
- `most_named_company_answers`: How many answers named it.
- `most_named_company_percent`: The same out of every answer on the topic.
- `finding`: In quotable-findings.csv, one sentence on the topic, ready to quote with its credit.
- `quote_with_credit`: The sentence with its credit and link, ready to paste.

On what buyers worry about, no company is named in any file. Read each percentage beside its answers, and do not add topics together, because one answer can count on more than one.

Every row of every file carries its market, edition, dates, credit, link, and licence, so a row you copy out still says where it came from.

These are results only. The data describes what AI engines said in the edition's answers; it does not explain why, and a low reading passes no judgement on a company.

## Load it

Each table is its own configuration. Load the company scores, then any topic table by name:

```python
from datasets import load_dataset

repo = "jjliddle/ai-authority-index-cyber-security-software-edition-1"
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

companies = pd.read_csv("hf://datasets/jjliddle/ai-authority-index-cyber-security-software-edition-1/results.csv")
```

To let an AI agent read the live Index instead, point it at the MCP server: https://thirdhemisphere.agency/mcp

## Always current: the live data

This file is a snapshot. The current results, every market's Standing Reports, and each company's CRISP™ score and history are live at https://thirdhemisphere.agency/ai-authority-index/data, updated as each edition publishes and each market is measured again:

- JSON API: https://thirdhemisphere.agency/api/public/v1 (OpenAPI 3.1: https://thirdhemisphere.agency/api/public/v1/openapi.json). This edition's results: https://thirdhemisphere.agency/api/public/v1/editions/cyber-security-software/results?section=cyber-security-software
- Feeds of new editions, new markets, and score changes: https://thirdhemisphere.agency/ai-authority-index/feed.xml (RSS), https://thirdhemisphere.agency/ai-authority-index/feed.atom (Atom), https://thirdhemisphere.agency/ai-authority-index/feed.json (JSON Feed)
- MCP server for AI agents (Claude, ChatGPT, Cursor): https://thirdhemisphere.agency/mcp

Read from the live source to stay current, and cite it as below.

## About the AI Authority Index™

Buyers now ask AI assistants which company to choose before they search, and the answer often settles the shortlist. The Index shows, market by market, which companies those answers put forward, which they caution against, and which they leave out.

Each edition asks a market's own buyer questions of five AI engines, reads every answer, and places each company the engines name. Companies named in 30 or more answers form the Leaderboard, each scored on all five CRISP™ factors and placed on the Star Chart. Every other company named is listed Under the Radar, with the number of answers that named it.

No company can pay to be included or to be placed, and Third Hemisphere's clients are measured on the same instrument as everyone else. An edition passes the publication gate before it publishes, and it stands until the next edition of that market replaces it.

AI Authority Index™, defined: https://thirdhemisphere.agency/glossary/ai-authority-index

## About CRISP™

CRISP™ takes its name from the initials of its five factors: Consensus, Reputation, Influence, Source, and Presence.

CRISP™ breaks one question, how do AI engines treat this company, into five that can each be measured and acted on. Consensus asks whether the engines agree. Reputation asks whether they speak in the company's favour. Influence asks whether trusted third parties back what is said. Source asks whether the company's own site can be read and trusted. Presence asks whether the engines bring the company up at all.

How CRISP™ is collected and scored: https://thirdhemisphere.agency/crisp-methodology

## About the author: Jeremy Liddle

Jeremy Liddle is the Executive Chair of Third Hemisphere and the author of the AI Authority Index™. He designed CRISP™, Third Hemisphere's AI-visibility measurement software behind the Index, and leads its development.

Jeremy Liddle, author of the AI Authority Index™: https://thirdhemisphere.agency/ai-authority-index/author

## About Third Hemisphere

Third Hemisphere (thirdhemisphere.agency) is a tech-enabled AI Authority Agency running public relations, marketing, and investor relations since 2014. Its CRISP™ technology has collected over 200,000 AI answers from seven AI engines, has fully mapped 160 Australian sectors, and powers the AI Authority Index™. The agency has worked with over 150 clients and is a Certified B Corporation.

Third Hemisphere: https://thirdhemisphere.agency/

## Keywords

AI Authority Index, AI visibility, AI SEO, generative engine optimisation, AI search, CRISP, Cyber Security Software

## Licence

Creative Commons Attribution 4.0 International (CC BY 4.0): https://creativecommons.org/licenses/by/4.0/. You may share and adapt the data for any purpose, provided you credit Third Hemisphere as below.

## How to cite

Third Hemisphere, AI Authority Index™, Cyber Security Software, Edition 1. https://doi.org/10.5281/zenodo.24146528

For example: Third Hemisphere, AI Authority Index™, Cyber Security Software, Edition 1, published 9 November 2026, https://doi.org/10.5281/zenodo.24146528.

## Trade marks

CRISP™ (Application No. 2711100) and AI Authority Index™ (Application No. 2711101) are trade marks of Third Hemisphere Pty Ltd, with applications to register them filed with IP Australia.

### BibTeX

```bibtex
@misc{third_hemisphere_ai_authority_index_cyber_security_software_cyber_security_edition_1,
  author = {{Third Hemisphere} and Liddle, Jeremy},
  title = {AI Authority Index: Cyber Security Software, Edition 1 (results)},
  year = {2026},
  publisher = {Third Hemisphere},
  howpublished = {https://thirdhemisphere.agency/ai-authority-index/cyber-security-software},
  doi = {10.5281/zenodo.24146528},
  note = {CC BY 4.0}
}
```
