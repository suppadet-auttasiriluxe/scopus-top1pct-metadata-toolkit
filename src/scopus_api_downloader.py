"""Scopus Search API Quota, Publication Benchmark & JSON Downloader.

Interactive CLI for querying Elsevier Scopus API rate limits, retrieving
publication counts and top-1% thresholds across all 27 ASJC subject areas,
downloading top-1% cited publication metadata as JSON, and merging legacy
subject-level .ris files.

Requires an Elsevier Scopus API key via the SCOPUS_API_KEY environment
variable or interactive masked prompt (optional SCOPUS_INST_TOKEN for
COMPLETE view / institutional entitlements).
"""

import csv
from datetime import datetime, timezone
import getpass
import json
import math
import os
import re
import time

import requests


DEFAULT_OUTPUT_DIR = os.path.join(".", "output")
SCOPUS_SEARCH_URL = "https://api.elsevier.com/content/search/scopus"

# 27 ASJC subject area codes defined by Elsevier Scopus
FIELDS = {
    "AGRI": "Agricultural and Biological Sciences",
    "ARTS": "Arts and Humanities",
    "BIOC": "Biochemistry, Genetics and Molecular Biology",
    "BUSI": "Business, Management and Accounting",
    "CENG": "Chemical Engineering",
    "CHEM": "Chemistry",
    "COMP": "Computer Science",
    "DECI": "Decision Sciences",
    "DENT": "Dentistry",
    "EART": "Earth and Planetary Sciences",
    "ECON": "Economics, Econometrics and Finance",
    "ENER": "Energy",
    "ENGI": "Engineering",
    "ENVI": "Environmental Science",
    "HEAL": "Health Professions",
    "IMMU": "Immunology and Microbiology",
    "MATE": "Materials Science",
    "MATH": "Mathematics",
    "MEDI": "Medicine",
    "NEUR": "Neuroscience",
    "NURS": "Nursing",
    "PHAR": "Pharmacology, Toxicology and Pharmaceutics",
    "PHYS": "Physics and Astronomy",
    "PSYC": "Psychology",
    "SOCI": "Social Sciences",
    "VETE": "Veterinary",
    "MULT": "Multidisciplinary",
}


def _calculate_top_percentage(count, percentage=0.01):
    """Calculate top-N% publication count using ceiling rounding."""
    return math.ceil(float(count) * percentage)


def _get_api_key():
    """Load the Scopus API key from SCOPUS_API_KEY or prompt securely."""
    env_key = os.getenv("SCOPUS_API_KEY", "").strip()
    if env_key:
        return env_key
    while True:
        key = getpass.getpass(
            "Enter your Elsevier Scopus API key (https://dev.elsevier.com/sc_apis.html): "
        ).strip()
        if key:
            return key
        print("API key cannot be empty.")


def _build_headers(api_key):
    """Build Elsevier API request headers (never passes API keys in URLs)."""
    headers = {
        "Accept": "application/json",
        "X-ELS-APIKey": api_key,
    }
    inst_token = os.getenv("SCOPUS_INST_TOKEN", "").strip()
    if inst_token:
        headers["X-ELS-Insttoken"] = inst_token
    return headers


def _prompt_output_directory(prompt_text):
    """Prompt for an output directory, creating it if needed."""
    raw = input(f"{prompt_text} [default: {DEFAULT_OUTPUT_DIR}]: ").strip()
    directory = raw if raw else DEFAULT_OUTPUT_DIR
    os.makedirs(directory, exist_ok=True)
    return directory


def main_menu():
    """Display the Scopus API downloader menu."""
    print("")
    print("===== Scopus Search API & RIS Utility Menu =====")
    print("0   Inquire current Scopus API key quota (1 API call)")
    print("1   Inquire all-time publication counts & top 1% across all 27 fields (27 calls)")
    print("2   Inquire publication counts & top 1% by field and year range (27 x years calls)")
    print("3   Download top 1% most-cited metadata for a field as JSON (25 items/call)")
    print("9   Merge subject-level scopus_<subj>.ris files into combined_with_subjarea.ris")


def function_0():
    """Query current weekly quota and reset timestamp for the provided API key."""
    print(
        "Querying API quota details (see https://dev.elsevier.com/api_key_settings.html)..."
    )
    api_key = _get_api_key()
    headers = _build_headers(api_key)

    response = requests.get(
        SCOPUS_SEARCH_URL,
        params={"query": "SUBJAREA(ECON)", "count": 1},
        headers=headers,
        timeout=30,
    )

    if response.status_code == 200:
        rate_limit = response.headers.get("X-RateLimit-Limit")
        rate_remaining = response.headers.get("X-RateLimit-Remaining")
        rate_reset = response.headers.get("X-RateLimit-Reset")

        reset_time = (
            datetime.fromtimestamp(int(rate_reset), tz=timezone.utc).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            if rate_reset
            else "Unknown"
        )

        print("\nAPI Quota Information:")
        print(f"API Quota Limit: {rate_limit}")
        print(f"API Remaining Quota: {rate_remaining}")
        print(f"API Quota Reset Time (UTC): {reset_time}")
    else:
        print(
            f"Error: Unable to retrieve API quota details. Status code: {response.status_code}"
        )


def function_1():
    """Query total and top-1% publication counts across all 27 ASJC fields."""
    start_time = time.time()
    print("Fetching total publication counts across all 27 Scopus fields...")
    api_key = _get_api_key()
    headers = _build_headers(api_key)

    publication_counts = {}
    total_fields = len(FIELDS)

    for i, (field_code, field_name) in enumerate(FIELDS.items(), start=1):
        print(f"\nProcessing field {i}/{total_fields}: {field_name} ({field_code})")
        response = requests.get(
            SCOPUS_SEARCH_URL,
            params={"query": f"SUBJAREA({field_code})", "count": 1},
            headers=headers,
            timeout=30,
        )
        if response.status_code == 200:
            data = response.json()
            publication_counts[field_code] = int(
                data["search-results"]["opensearch:totalResults"]
            )
        else:
            publication_counts[field_code] = "Error"

        progress = (i / total_fields) * 100
        print(f"Progress: {progress:.2f}% complete")

    print("\n| Field   | Full Name                                    | Publications | Top 1% Count |")
    print("|---------|----------------------------------------------|--------------|--------------|")
    for field_code, count in publication_counts.items():
        if count != "Error":
            top_one_percent = _calculate_top_percentage(count)
            print(
                f"| {field_code:<7} | {FIELDS[field_code]:<44} | {count:<12} | {top_one_percent:<12} |"
            )
        else:
            print(
                f"| {field_code:<7} | {FIELDS[field_code]:<44} | Error        | Error        |"
            )

    export = input("\nExport this table as CSV? (yes/no): ").strip().lower()
    if export in {"yes", "y"}:
        directory = _prompt_output_directory("Output directory for CSV")
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filepath = os.path.join(directory, f"publication_counts_{timestamp}.csv")

        with open(filepath, mode="w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["Field Code", "Full Name", "Publications", "Top 1% Count"])
            for field_code, count in publication_counts.items():
                if count != "Error":
                    writer.writerow(
                        [
                            field_code,
                            FIELDS[field_code],
                            count,
                            _calculate_top_percentage(count),
                        ]
                    )
                else:
                    writer.writerow([field_code, FIELDS[field_code], "Error", "Error"])
        print(f"Data exported to {filepath}")

    formatted_time = time.strftime("%H:%M:%S", time.gmtime(time.time() - start_time))
    print(f"Time elapsed: {formatted_time}")


def function_2():
    """Query publication counts and top-1% targets by field and publication year."""
    start_time = time.time()
    print("Fetching publication counts across all 27 fields for a year range...")
    api_key = _get_api_key()
    headers = _build_headers(api_key)

    start_year = int(input("Enter the start year (e.g., 2017): "))
    end_year = int(input("Enter the end year (e.g., 2024): "))

    publication_counts = {}
    total_fields = len(FIELDS)

    for i, (field_code, field_name) in enumerate(FIELDS.items(), start=1):
        print(f"\nProcessing field {i}/{total_fields}: {field_name} ({field_code})")
        yearly_data = {}
        for year in range(start_year, end_year + 1):
            response = requests.get(
                SCOPUS_SEARCH_URL,
                params={"query": f"SUBJAREA({field_code})", "date": year, "count": 1},
                headers=headers,
                timeout=30,
            )
            if response.status_code == 200:
                data = response.json()
                yearly_data[year] = int(
                    data["search-results"]["opensearch:totalResults"]
                )
            else:
                yearly_data[year] = "Error"

        publication_counts[field_code] = yearly_data
        print(f"Progress: {(i / total_fields) * 100:.2f}% complete")

    print("\n| Field   | Full Name                                    | Total   | Top 1%  |", end="")
    for year in range(start_year, end_year + 1):
        print(f" {year:<8} {year}_top1%", end="")
    print()

    for field_code, yearly_data in publication_counts.items():
        valid_vals = [v for v in yearly_data.values() if isinstance(v, int)]
        total_count = sum(valid_vals)
        total_top1 = _calculate_top_percentage(total_count)
        print(
            f"| {field_code:<7} | {FIELDS[field_code]:<44} | {total_count:<7} | {total_top1:<7} |",
            end="",
        )
        for year in range(start_year, end_year + 1):
            count = yearly_data[year]
            top1 = _calculate_top_percentage(count) if isinstance(count, int) else "Error"
            print(f" {str(count):<8} {str(top1):<8}", end="")
        print()

    export = input("\nExport this table as CSV? (yes/no): ").strip().lower()
    if export in {"yes", "y"}:
        directory = _prompt_output_directory("Output directory for CSV")
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filepath = os.path.join(directory, f"publication_counts_{timestamp}.csv")

        with open(filepath, mode="w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            header = ["Field Code", "Full Name", "Total", "Top 1%"]
            for year in range(start_year, end_year + 1):
                header.extend([f"{year}", f"{year}_top1%"])
            writer.writerow(header)

            for field_code, yearly_data in publication_counts.items():
                valid_vals = [v for v in yearly_data.values() if isinstance(v, int)]
                total_count = sum(valid_vals)
                row = [
                    field_code,
                    FIELDS[field_code],
                    total_count,
                    _calculate_top_percentage(total_count),
                ]
                for year in range(start_year, end_year + 1):
                    count = yearly_data.get(year, "Error")
                    top1 = (
                        _calculate_top_percentage(count)
                        if isinstance(count, int)
                        else "Error"
                    )
                    row.extend([count, top1])
                writer.writerow(row)
        print(f"Data exported to {filepath}")

    formatted_time = time.strftime("%H:%M:%S", time.gmtime(time.time() - start_time))
    print(f"Time elapsed: {formatted_time}")


def function_3():
    """Download top 1% cited publications for one field sorted by -citedby-count."""
    start_time = time.time()
    print("\nDownload top 1% most-cited metadata for a Scopus subject area (JSON).")
    print("Available field codes:")
    for code, name in FIELDS.items():
        print(f"  {code}: {name}")

    field_code = input("\nEnter field code (e.g., DENT or ECON): ").strip().upper()
    if field_code not in FIELDS:
        print("Invalid field code.")
        return

    view_choice = (
        input("Select Scopus API view (STANDARD or COMPLETE) [default: STANDARD]: ")
        .strip()
        .upper()
    )
    view = view_choice if view_choice in {"STANDARD", "COMPLETE"} else "STANDARD"

    api_key = _get_api_key()
    headers = _build_headers(api_key)
    query = f"SUBJAREA({field_code})"

    response = requests.get(
        SCOPUS_SEARCH_URL,
        params={"query": query, "count": 1},
        headers=headers,
        timeout=30,
    )
    if response.status_code != 200:
        print(
            f"Error fetching publication count (HTTP {response.status_code}). Check your API key."
        )
        return

    total_publications = int(
        response.json()["search-results"]["opensearch:totalResults"]
    )
    top_1_percent_count = _calculate_top_percentage(total_publications)
    print(f"Total publications in {FIELDS[field_code]}: {total_publications}")
    print(f"Top 1% target count: {top_1_percent_count}")

    all_metadata = {"field": FIELDS[field_code], "view": view, "publications": []}
    retrieved_count = 0
    start_index = 0
    count_per_request = 25

    while retrieved_count < top_1_percent_count:
        items_to_fetch = min(top_1_percent_count - retrieved_count, count_per_request)
        response = requests.get(
            SCOPUS_SEARCH_URL,
            params={
                "query": query,
                "sort": "-citedby-count",
                "start": start_index,
                "count": items_to_fetch,
                "view": view,
            },
            headers=headers,
            timeout=30,
        )
        if response.status_code != 200:
            print(
                f"Stopped at start_index={start_index} (HTTP {response.status_code})."
            )
            break

        results = response.json().get("search-results", {}).get("entry", [])
        if not results:
            break

        all_metadata["publications"].extend(results)
        retrieved_count += len(results)
        start_index += items_to_fetch
        progress = (retrieved_count / top_1_percent_count) * 100
        print(
            f"Progress: {progress:.2f}% ({retrieved_count}/{top_1_percent_count} retrieved)"
        )

    save_json = input("\nSave raw metadata as JSON? (yes/no): ").strip().lower()
    if save_json in {"yes", "y"}:
        directory = _prompt_output_directory("Output directory for JSON")
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filepath = os.path.join(
            directory,
            f"top_1_percent_{field_code}_metadata_sorted_by_citedby_{timestamp}.json",
        )
        with open(filepath, mode="w", encoding="utf-8") as file:
            json.dump(all_metadata, file, indent=4)
        print(f"All metadata saved to {filepath}")

    formatted_time = time.strftime("%H:%M:%S", time.gmtime(time.time() - start_time))
    print(f"Time elapsed: {formatted_time}")


def function_9():
    """Combine flat scopus_<subj>.ris files into one file with SUBJAREA tags."""
    folder_path = input("Enter folder path containing scopus_<subj>.ris files: ").strip()
    if not os.path.isdir(folder_path):
        print(f"Error: Folder '{folder_path}' does not exist.")
        return

    all_ris_data = []
    subject_area_pattern = r"^scopus_([a-zA-Z]+)"
    ris_files = sorted(
        f
        for f in os.listdir(folder_path)
        if f.lower().endswith(".ris") and f != "combined_with_subjarea.ris"
    )
    total_files = len(ris_files)
    print(f"Found {total_files} RIS files to process.")

    if total_files == 0:
        return

    total_records_processed = 0
    for idx, filename in enumerate(ris_files, start=1):
        print(f"Processing file {idx}/{total_files}: {filename}...")
        match = re.match(subject_area_pattern, filename)
        if not match:
            print(f"Skipping '{filename}': could not extract subject area code.")
            continue

        subject_area_code = match.group(1)
        with open(os.path.join(folder_path, filename), "r", encoding="utf-8") as file:
            lines = file.readlines()

        new_lines = []
        record_processed = 0
        for line in lines:
            new_lines.append(line)
            if line.startswith("ER  -"):
                new_lines.append(f"SUBJAREA  - {subject_area_code}\n")
                record_processed += 1
                total_records_processed += 1

        all_ris_data.extend(new_lines)
        print(f"  Processed {record_processed} records.")

    output_filename = os.path.join(folder_path, "combined_with_subjarea.ris")
    with open(output_filename, "w", encoding="utf-8") as output_file:
        output_file.writelines(all_ris_data)

    print(
        f"Combined {total_records_processed} records into: {output_filename}"
    )


def main():
    """Run the interactive Scopus Search API CLI."""
    print("===== Scopus Top 1% Metadata Search & JSON Exporter =====")
    while True:
        main_menu()
        selection = input('Select an option (0, 1, 2, 3, 9, or "exit"): ').strip()

        if selection.lower() == "exit":
            print("Exiting the program. Goodbye!")
            break
        if selection == "0":
            function_0()
        elif selection == "1":
            function_1()
        elif selection == "2":
            function_2()
        elif selection == "3":
            function_3()
        elif selection == "9":
            function_9()
        else:
            print("Invalid selection. Choose 0, 1, 2, 3, 9, or 'exit'.")


if __name__ == "__main__":
    main()
