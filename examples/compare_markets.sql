-- DuckDB reads the files straight from GitHub. Each row names its market, so markets stack with no clean-up.
-- duckdb < compare_markets.sql
INSTALL httpfs; LOAD httpfs;

SELECT market, count(*) AS companies_named, count(crisp_score) AS on_the_leaderboard,
       round(median(reputation), 0) AS middle_reputation, max(updated) AS updated
FROM read_csv([
  'https://raw.githubusercontent.com/Third-Hemisphere-PL/ai-authority-index-data/main/editions/supermarkets/edition-1/results.csv',
  'https://raw.githubusercontent.com/Third-Hemisphere-PL/ai-authority-index-data/main/editions/payments/edition-1/results.csv',
  'https://raw.githubusercontent.com/Third-Hemisphere-PL/ai-authority-index-data/main/editions/higher-education/edition-1/results.csv'
], union_by_name = true)
GROUP BY market ORDER BY market;
-- Source: Third Hemisphere, AI Authority Index™, CC BY 4.0. https://thirdhemisphere.agency/ai-authority-index
