# Scopus Top 1% Cited Publications Metadata Toolkit

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![R](https://img.shields.io/badge/R-RIS%20Parser-276DC3)
![API](https://img.shields.io/badge/API-Elsevier%20Scopus-orange)
![License](https://img.shields.io/badge/License-MIT-brightgreen)
![Purpose](https://img.shields.io/badge/Purpose-Research%20Replicability-purple)

A Python and R toolkit developed to query publication benchmarks via the **Elsevier Scopus Search API**, systematically manage and verify top 1% most-cited `.ris` exports across all **27 ASJC subject areas** (2017–2024), and consolidate multi-field records with provenance tags for bibliometric and AI-impact research.

---

## Overview & Research Context

Built in January 2025 during a **Research Assistantship at the University of Turin** in collaboration with **Fazliddin Shermatov** under **Prof. Aldo Geuna**. This repository provides the replication code and reference publication-count benchmark (`2025-01-18`) used to verify completeness across all **216 field-year slices** (`27 ASJC fields × 8 years`).

### Authorized Use Notice
- **Code & Aggregate Benchmark Only**: No proprietary article-level `.ris` or `.json` datasets, API keys, institutional tokens, or local user paths are stored in this repository.
- **API Credentials**: Users must obtain their own Elsevier Developer API key ([dev.elsevier.com](https://dev.elsevier.com/sc_apis.html)) and adhere to Elsevier's API quotas and institutional licensing terms.

---

## Data Collection Challenges & Methodological Design

Assembling complete abstracts, keywords, and author affiliations for the top 1% most-cited Scopus papers presents several platform constraints that shaped this pipeline:

1. **RIS Chosen Over CSV to Prevent Field Truncation**: Large multi-author publications (e.g., `10.1126/science.aap8757`) exceed CSV's ~35,000-character cell limits in affiliation/author fields, causing silent truncation or broken rows. Exporting in **RIS** preserves complete author, abstract, keyword, and funding records.
2. **API Entitlements vs. Web Export Limits**:
   - Standard Scopus Search API keys return basic metadata (`STANDARD` view: title, journal, citation count, open-access flag) without abstracts, keywords, or full author lists, and offset pagination caps at 5,000 results per query unless using `COMPLETE` view with institutional authorization and cursor pagination.
   - Scopus web exports include full abstracts and keywords but cap exports at **20,000 records per query** (exceeded by aggregate multi-year top-1% totals in large fields such as `MEDI` at `76,687` or `ENGI` at `64,264`).
3. **Field × Year Stratification (2017–2024)**: Partitioning each ASJC subject area by single publication year keeps every top-1% slice well below the 20,000-record ceiling (the largest single-year slice in [`data/publication_counts_2025-01-18.csv`](data/publication_counts_2025-01-18.csv) is `MEDI 2021` at `10,883` top-1% records).
4. **Completeness Verification**: `scopus_ris_workflow_manager.py` generates expected top-1% counts (`ceil(total * 0.01)`) directly from the Scopus API (`publication_counts_*.csv`) and audits downloaded `.ris` files (`ER  -` record counts -> `record_summary.csv`) to guarantee zero missing records across every slice.
5. **Cross-Field Overlap Note**: Because journals/articles can belong to multiple ASJC subject areas (e.g., `10.1080/10705519909540118` appearing in both `MATH` and `SOCI`), combining all fields preserves per-field provenance via `SUBJAREA  -` and `PUBYEAR  -` tags so downstream pipelines can deduplicate by DOI/EID as needed.

---

## Toolkit Components

### 1. RIS Download Management & Completeness Audit (`src/scopus_ris_workflow_manager.py`)

Interactive 5-step workflow CLI ([`src/scopus_ris_workflow_manager.py`](src/scopus_ris_workflow_manager.py)):

| Option | Stage | Function |
|---|---|---|
| **1** | **API Benchmark Counts** | Queries all 27 ASJC fields across a year range (`27 × years` API calls), computes `ceil(count * 0.01)` top-1% targets, and exports `publication_counts_<timestamp>.csv`. |
| **2** | **Prepare Field Subfolders** | Creates standardized `<CODE> - <Full Name>` directories for all 27 ASJC fields. |
| **3** | **Standardize Filenames** | Reads `PY  - YYYY` inside each downloaded `scopus*.ris` file and renames it to `scopus_<FIELD>_<YEAR>.ris`. |
| **4** | **Completeness Audit** | Counts `ER  -` records across every field and year and writes `record_summary.csv` to cross-check against the API benchmark CSV. |
| **5** | **Consolidate Master RIS** | Merges all subfolder `.ris` files into `combined_with_subjarea_pubyear.ris` (non-destructively), appending `SUBJAREA  - <CODE>` and `PUBYEAR  - <YEAR>` after each `ER  -` delimiter. |

*(Note: An obsolete experimental Selenium auto-export prototype blocked by Scopus bot protection was removed during sanitization.)*

### 2. Scopus Search API Downloader & Legacy Merger (`src/scopus_api_downloader.py`)

CLI utility ([`src/scopus_api_downloader.py`](src/scopus_api_downloader.py)) supporting:
- **0**: Inspect current weekly API quota headers (`X-RateLimit-Limit`, `X-RateLimit-Remaining`, reset timestamp).
- **1**: All-time publication counts and top-1% thresholds across all 27 fields.
- **2**: Field × year publication counts and top-1% CSV export.
- **3**: Download top-1% metadata sorted by `-citedby-count` as JSON (`STANDARD` or `COMPLETE` view; up to API pagination limits).
- **9**: Merge flat `scopus_<subj>.ris` files into `combined_with_subjarea.ris` with `SUBJAREA  -` tags.

### 3. R RIS Citation & URL Extractor (`src/parse_ris_citations.R`)

Lightweight R script ([`src/parse_ris_citations.R`](src/parse_ris_citations.R)) using `revtools` and base regex to parse `N1  -` note metadata and `UR  -` URLs from exported `.ris` files into a structured data frame.

### 4. Reference Benchmark Dataset (`data/publication_counts_2025-01-18.csv`)

Aggregate Scopus field-by-year publication totals and top-1% targets (`2017–2024`) captured on **January 18, 2025** ([`data/publication_counts_2025-01-18.csv`](data/publication_counts_2025-01-18.csv)):

![Scopus Top 1% Publication Counts Across 27 ASJC Fields (2017–2024)](docs/images/scopus_top1pct_counts_table.jpg)

---

## Setup & Usage

### Prerequisites
- **Python 3.11+**
- **Elsevier Scopus API Key** (free developer registration at [dev.elsevier.com/sc_apis.html](https://dev.elsevier.com/sc_apis.html); optional `SCOPUS_INST_TOKEN` for `COMPLETE` view)
- **R** with `revtools` (only if running `src/parse_ris_citations.R`)

### Installation

```bash
git clone https://github.com/suppadet-auttasiriluxe/scopus-top1pct-metadata-toolkit.git
cd scopus-top1pct-metadata-toolkit
pip install -r requirements.txt
```

Set `SCOPUS_API_KEY` (see [`.env.example`](.env.example)), or enter it interactively via masked prompt at runtime:

```bash
# Run the RIS workflow & completeness manager
python src/scopus_ris_workflow_manager.py

# Or run the Scopus Search API downloader
python src/scopus_api_downloader.py

# Or parse citation fields from a .ris file in R
Rscript src/parse_ris_citations.R path/to/your_export.ris
```

### Helpful Elsevier API Documentation
- [Scopus API Guide (PDF)](https://dev.elsevier.com/guides/Scopus%20API%20Guide_V1_20230907.pdf)
- [Scopus Search API Reference](https://dev.elsevier.com/documentation/SCOPUSSearchAPI.wadl#d1e33)
- [Scopus Search Tips & URL Encoding](https://dev.elsevier.com/sc_search_tips.html)
- [API Key Settings, Quotas, Views & Cursor Pagination](https://dev.elsevier.com/api_key_settings.html)

---

## Repository Structure

```text
├── src/
│   ├── scopus_ris_workflow_manager.py  # 5-stage RIS folder/rename/audit/merge pipeline
│   ├── scopus_api_downloader.py        # Scopus Search API quota, count & JSON exporter
│   └── parse_ris_citations.R           # R script parsing N1/UR fields from .ris exports
├── data/
│   └── publication_counts_2025-01-18.csv  # Aggregate 27-field x 2017-2024 Scopus benchmark
├── docs/
│   └── images/
│       └── scopus_top1pct_counts_table.jpg # Snapshot of 27 ASJC fields x 2017-2024 top-1% counts
├── .env.example                        # Template for SCOPUS_API_KEY & optional SCOPUS_INST_TOKEN
├── .gitignore                          # Excludes .env, .ris, .json, outputs & R/IDE artifacts
├── LICENSE                             # MIT License
├── requirements.txt                    # Python dependency (requests)
└── README.md
```

---

## Attribution & License

- **Author**: Suppadet Auttasiriluxe
- **Research Context**: Research Assistantship, University of Turin — Collaborating with **Fazliddin Shermatov** under **Prof. Aldo Geuna**
- **License**: MIT License — see [`LICENSE`](LICENSE) for details.
