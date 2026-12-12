# Parse citation counts (N1) and Scopus URLs (UR) from an exported .ris file.
# Usage: Rscript src/parse_ris_citations.R path/to/scopus_export.ris
# Optional install: install.packages("revtools")

library(revtools)

args <- commandArgs(trailingOnly = TRUE)
ris_file <- if (length(args) >= 1) args[1] else "./data/sample_scopus.ris"

if (!file.exists(ris_file)) {
  stop(paste("RIS file not found:", ris_file))
}

ris_data_raw <- readLines(ris_file, warn = FALSE)

# Extract citation note lines ("N1  -") and split delimited tokens
n1_lines <- grep("^N1  -", ris_data_raw, value = TRUE)
deconcatenated_data <- strsplit(n1_lines, ";|:")

deconcatenated_df <- data.frame(
  Part1 = sapply(deconcatenated_data, "[", 1),
  Part2 = sapply(deconcatenated_data, "[", 2),
  Part3 = sapply(deconcatenated_data, "[", 3),
  Part4 = as.numeric(sapply(deconcatenated_data, "[", 4)),
  stringsAsFactors = FALSE
)

# Extract article URL lines ("UR  -")
ur_lines <- grep("^UR  -", ris_data_raw, value = TRUE)
if (length(ur_lines) == nrow(deconcatenated_df)) {
  deconcatenated_df$Part0 <- ur_lines
}
