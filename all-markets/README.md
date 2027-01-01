# AI Authority Index: every live market (results)

The published results of Third Hemisphere's AI Authority Index™ for every live market, in one place. Each file holds the editions' own rows, one market after another, and each row names its market, its edition, and its dates.

## The files

- `all-markets-results.csv`: every company each edition names, with its scores.
- `all-markets-topics.csv`: what the answers did on each topic, and the company they named most.
- `all-markets-quotable-findings.csv`: one sentence for each topic, with its credit and link.

A market whose edition was last updated before its topics were stored is in the first file only.

## Reading across markets

Each market has its own companies, its own questions, and its own dates. A CRISP™ score places a company in its own market, so do not rank companies from different markets against each other.

## The editions

- Aged Care and Home Care, Edition 1, published 23 December 2026, updated 1 January 2027: https://thirdhemisphere.agency/ai-authority-index/aged-care-and-home-care
- Automotive, Edition 1, published 10 November 2026, updated 31 December 2026: https://thirdhemisphere.agency/ai-authority-index/automotive
- Business Banking, Edition 1, published 3 November 2026, updated 31 December 2026: https://thirdhemisphere.agency/ai-authority-index/business-banking
- Construction Software, Edition 1, published 10 November 2026, updated 1 January 2027: https://thirdhemisphere.agency/ai-authority-index/construction-software
- Consumer Banking, Edition 1, published 3 November 2026, updated 31 December 2026: https://thirdhemisphere.agency/ai-authority-index/consumer-banking
- Cyber Security Services, Edition 1, published 3 November 2026, updated 31 December 2026: https://thirdhemisphere.agency/ai-authority-index/cyber-security-services
- Cyber Security Software, Edition 1, published 9 November 2026, updated 31 December 2026: https://thirdhemisphere.agency/ai-authority-index/cyber-security-software
- Digital Health, Edition 1, published 3 November 2026, updated 1 January 2027: https://thirdhemisphere.agency/ai-authority-index/digital-health
- Higher Education, Edition 1, published 26 December 2026, updated 31 December 2026: https://thirdhemisphere.agency/ai-authority-index/higher-education
- Home Loans, Edition 1, published 2 November 2026, updated 16 December 2026: https://thirdhemisphere.agency/ai-authority-index/home-loans
- Hydrogen, Edition 1, published 10 November 2026, updated 1 January 2027: https://thirdhemisphere.agency/ai-authority-index/hydrogen
- Payments, Edition 1, published 3 November 2026, updated 31 December 2026: https://thirdhemisphere.agency/ai-authority-index/payments
- Personal Lending, Edition 1, published 1 October 2026, updated 1 January 2027: https://thirdhemisphere.agency/ai-authority-index/personal-lending
- Private Health Insurance, Edition 1, published 21 December 2026, updated 25 December 2026: https://thirdhemisphere.agency/ai-authority-index/private-health-insurance
- Property Development, Edition 1, published 3 November 2026, updated 1 January 2027: https://thirdhemisphere.agency/ai-authority-index/property-development
- Property Valuation, Edition 1, published 29 December 2026, updated 1 January 2027: https://thirdhemisphere.agency/ai-authority-index/property-valuation
- Solar and Batteries, Edition 1, published 10 November 2026, updated 15 November 2026: https://thirdhemisphere.agency/ai-authority-index/solar-and-batteries
- Superannuation, Edition 1, published 28 November 2026: https://thirdhemisphere.agency/ai-authority-index/superannuation
- Supermarkets, Edition 1, published 3 November 2026, updated 31 December 2026: https://thirdhemisphere.agency/ai-authority-index/supermarkets
- Telecommunications, Edition 1, published 1 January 2027: https://thirdhemisphere.agency/ai-authority-index/telecommunications

## The columns of all-markets-results.csv

- `company`: The company's name, as the edition page prints it.
- `star_chart_cell`: The Star Chart cell the edition places the company in; empty for a company Under the Radar the Star Chart does not place.
- `group`: "leaderboard" for a company on the Leaderboard: named in enough answers to be scored on all five factors, with a CRISP™ score. "under_the_radar" for a company the engines named too rarely to score, listed with the answers that named it and no CRISP™ score.
- `crisp_score`: The CRISP™ score out of 100, printed only for a company scored on all five factors; empty otherwise.
- `consensus`: Consensus, out of 100, where the edition prints it.
- `reputation`: Reputation, out of 100.
- `influence`: Influence, out of 100, printed only for a company scored on all five factors.
- `source`: Source, out of 100, printed only for a company scored on all five factors.
- `source_estimated`: Set only where the Source is estimated, because the company's own website was down when we read it: the note the edition page prints beside that Source, saying why and that a reading will replace it once the site is back. An estimated Source is the median Source of this Leaderboard's companies whose own sites we read for the same edition. Empty for every Source read from the company's own site.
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

## The columns of the topic files

- `topic_group`: The kind of topic: a product, what buyers look for, who is buying, what buyers worry about, or a buying step.
- `topic`: The topic the questions were about.
- `question_side`: "what to choose", or "what to avoid" on a topic buyers worry about.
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

## Pro: every market, at full speed

Reading and citing this data is free. Pro gives a key 600 calls a minute, 500,000 a day, whole markets of up to 5,000 companies in one call, every company's results by topic, and a named contact, by monthly subscription. The files here stay free under the licence below. Company results by topic come under their own licence.

See the price and get a key: https://thirdhemisphere.agency/ai-authority-index/data?utm_source=readme&utm_medium=index-data&utm_campaign=pro#pro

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

## Licence

Creative Commons Attribution 4.0 International (CC BY 4.0): https://creativecommons.org/licenses/by/4.0/. You may share and adapt the data for any purpose, provided you print each row's credit and link its page.

## Trade marks

CRISP™ (Application No. 2711100) and AI Authority Index™ (Application No. 2711101) are trade marks of Third Hemisphere Pty Ltd, with applications to register them filed with IP Australia.
