# Load one edition in base R and draw how often AI engines name each company.
raw <- "https://raw.githubusercontent.com/Third-Hemisphere-PL/ai-authority-index-data/main/editions"
market <- "supermarkets"
companies <- read.csv(file.path(raw, market, "edition-1", "results.csv"), encoding = "UTF-8")

# An NA score means too few answers named the company to score it. It is not a zero.
scored <- companies[!is.na(companies$crisp_score), ]
scored <- scored[order(-scored$crisp_score), ]
print(scored[, c("company", "star_chart_cell", "crisp_score", "reputation", "presence")])

top <- head(scored[order(-scored$named_percent), ], 10)
par(mar = c(5, 10, 3, 1))
barplot(rev(top$named_percent), names.arg = rev(top$company), horiz = TRUE, las = 1,
        xlab = "Named in this percentage of answers", main = paste("AI Authority Index™:", top$market[1]))
mtext(paste("Source:", top$credit[1]), side = 1, line = 4, cex = 0.7)
