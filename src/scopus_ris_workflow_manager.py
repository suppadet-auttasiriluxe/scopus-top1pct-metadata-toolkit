"""Scopus Top 1% RIS Download Management & Completeness Audit Toolkit.

Interactive 5-stage CLI for querying yearly Scopus publication benchmarks via
the Elsevier Search API, scaffolding subject-area folders, standardizing
downloaded .ris filenames, auditing record completeness against API benchmarks,
and merging all slices with SUBJAREA and PUBYEAR metadata tags.
"""

from collections import defaultdict
import csv
from datetime import datetime
import getpass
import math
import os
import re
import time

import requests


DEFAULT_WORK_DIR = os.path.join(".", "output", "scopus_top1pct")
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
    """Build Elsevier API headers without leaking credentials in query strings."""
    headers = {
        "Accept": "application/json",
        "X-ELS-APIKey": api_key,
    }
    inst_token = os.getenv("SCOPUS_INST_TOKEN", "").strip()
    if inst_token:
        headers["X-ELS-Insttoken"] = inst_token
    return headers


def _prompt_work_directory(prompt_text, create_if_missing=False):
    """Resolve the working directory from SCOPUS_WORK_DIR or interactive prompt."""
    default_dir = os.getenv("SCOPUS_WORK_DIR", "").strip() or DEFAULT_WORK_DIR
    raw = input(f"{prompt_text} [default: {default_dir}]: ").strip()
    directory = raw if raw else default_dir
    if create_if_missing:
        os.makedirs(directory, exist_ok=True)
    return directory


def main_menu():
    """Display the 5-stage RIS workflow management menu."""
    print("")
    print("===== Scopus Top 1% RIS Workflow & Audit Menu =====")
    print("1   Query Scopus API publication counts & top 1% cutoffs across 27 fields x years")
    print("2   Create standardized <CODE> - <Full Name> subfolders for all 27 fields")
    print("3   Rename scopus*.ris files in subfolders to scopus_<FIELD>_<YEAR>.ris")
    print("4   Summarize .ris record counts per field & year and export record_summary.csv")
    print("5   Combine all subfolder .ris files with SUBJAREA and PUBYEAR metadata tags")


def inquire_field_year_counts():
    """Query Scopus publication totals and top 1% targets for 27 fields by year."""
    start_time = time.time()
    print("Querying Scopus publication counts across all 27 fields by year...")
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

    export = input("\nExport this benchmark as CSV? (yes/no): ").strip().lower()
    if export in {"yes", "y"}:
        directory = _prompt_work_directory(
            "Output directory for benchmark CSV", create_if_missing=True
        )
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


def create_field_subfolders():
    """Create standardized <CODE> - <Full Name> subfolders for all 27 fields."""
    main_directory = _prompt_work_directory(
        "Main directory where field subfolders will be created",
        create_if_missing=True,
    )

    for code, description in FIELDS.items():
        folder_name = f"{code} - {description}"
        folder_path = os.path.join(main_directory, folder_name)
        os.makedirs(folder_path, exist_ok=True)
        print(f"Created/verified folder: {folder_path}")

    print("All 27 field subfolders are ready.")


def rename_ris_files():
    """Rename scopus*.ris files in field subfolders to scopus_<FIELD>_<YEAR>.ris."""
    main_directory = _prompt_work_directory(
        "Main directory containing field subfolders"
    )
    if not os.path.isdir(main_directory):
        print(f"Directory does not exist: {main_directory}")
        return

    subfolders = sorted(
        f
        for f in os.listdir(main_directory)
        if os.path.isdir(os.path.join(main_directory, f))
    )
    total_subfolders = len(subfolders)
    total_files = 0
    renamed_files = 0

    for idx, folder_name in enumerate(subfolders, start=1):
        folder_path = os.path.join(main_directory, folder_name)
        field_code = folder_name.split(" - ")[0]
        files_in_subfolder = sorted(
            f
            for f in os.listdir(folder_path)
            if f.lower().startswith("scopus") and f.lower().endswith(".ris")
        )
        print(
            f"\nProcessing subfolder {idx}/{total_subfolders}: {folder_name} ({len(files_in_subfolder)} files)"
        )

        renaming_operations = {}
        for file_name in files_in_subfolder:
            total_files += 1
            file_path = os.path.join(folder_path, file_name)
            try:
                with open(file_path, "r", encoding="utf-8") as file:
                    content = file.read()
                match = re.search(r"PY  - (\d{4})", content)
                if match:
                    publication_year = match.group(1)
                    renaming_operations[file_name] = (
                        f"scopus_{field_code}_{publication_year}.ris"
                    )
                else:
                    print(f"  Year (PY  -) not found in: {file_name}")
            except Exception as e:
                print(f"  Error reading {file_name}: {e}")

        for old_name, new_name in renaming_operations.items():
            if old_name == new_name:
                continue
            old_path = os.path.join(folder_path, old_name)
            new_path = os.path.join(folder_path, new_name)
            try:
                os.rename(old_path, new_path)
                print(f"  Renamed: {old_name} -> {new_name}")
                renamed_files += 1
            except Exception as e:
                print(f"  Error renaming {old_name}: {e}")

    print("\nRenaming completed.")
    print(f"Total .ris files inspected: {total_files}")
    print(f"Total files renamed: {renamed_files}")


def summarize_ris_records():
    """Count ER  - records per field and year across subfolders and export CSV."""
    main_directory = _prompt_work_directory(
        "Main directory containing field subfolders"
    )
    if not os.path.isdir(main_directory):
        print(f"Directory does not exist: {main_directory}")
        return

    years = list(range(2017, 2025))
    summary_data = defaultdict(
        lambda: {"Full Name": "", **{str(year): 0 for year in years}}
    )
    subfolders = sorted(
        f
        for f in os.listdir(main_directory)
        if os.path.isdir(os.path.join(main_directory, f))
    )

    for idx, folder_name in enumerate(subfolders, start=1):
        folder_path = os.path.join(main_directory, folder_name)
        field_code, _, full_name = folder_name.partition(" - ")
        if not field_code or not full_name:
            print(f"Skipping folder with unexpected name format: {folder_name}")
            continue

        if not summary_data[field_code]["Full Name"]:
            summary_data[field_code]["Full Name"] = full_name

        files_in_subfolder = sorted(
            f
            for f in os.listdir(folder_path)
            if f.lower().startswith("scopus") and f.lower().endswith(".ris")
        )
        print(
            f"Processing subfolder {idx}/{len(subfolders)}: {folder_name} ({len(files_in_subfolder)} files)"
        )

        for file_name in files_in_subfolder:
            year_match = re.search(r"_(\d{4})\.ris$", file_name)
            if not year_match:
                print(f"  Skipping file without _YYYY.ris suffix: {file_name}")
                continue
            year = year_match.group(1)
            if year not in summary_data[field_code]:
                summary_data[field_code][year] = 0

            file_path = os.path.join(folder_path, file_name)
            try:
                with open(file_path, "r", encoding="utf-8") as file:
                    record_count = file.read().count("ER  -")
                summary_data[field_code][year] += record_count
            except Exception as e:
                print(f"  Error reading {file_name}: {e}")

    header = ["Field Code", "Full Name"] + [f"{year}_top1%" for year in years]
    print("\nFinal Summary:")
    print(f"{header[0]:<10} {header[1]:<44} " + " ".join(header[2:]))
    for field_code, data in summary_data.items():
        row = [field_code, data["Full Name"]] + [data[str(year)] for year in years]
        print(f"{row[0]:<10} {row[1]:<44} " + " ".join(map(str, row[2:])))

    save_csv = input("\nSave summary to record_summary.csv? (yes/no): ").strip().lower()
    if save_csv in {"yes", "y"}:
        save_location = _prompt_work_directory(
            "Directory to save record_summary.csv", create_if_missing=True
        )
        csv_file_path = os.path.join(save_location, "record_summary.csv")
        with open(csv_file_path, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(header)
            for field_code, data in summary_data.items():
                writer.writerow(
                    [field_code, data["Full Name"]]
                    + [data[str(year)] for year in years]
                )
        print(f"Summary saved to {csv_file_path}")


def combine_ris_files():
    """Merge all subfolder .ris files into combined_with_subjarea_pubyear.ris."""
    main_folder_path = _prompt_work_directory(
        "Main directory containing field subfolders"
    )
    if not os.path.isdir(main_folder_path):
        print(f"Error: Folder '{main_folder_path}' does not exist.")
        return

    subject_area_pattern = r"^scopus_([a-zA-Z]+)"
    publication_year_pattern = r"_(\d{4})\.ris$"
    subfolders = sorted(
        folder
        for folder in os.listdir(main_folder_path)
        if os.path.isdir(os.path.join(main_folder_path, folder))
    )

    if not subfolders:
        print("No subfolders found in the specified directory.")
        return

    all_ris_data = []
    total_records_processed = 0

    for idx, subfolder in enumerate(subfolders, start=1):
        if not subfolder[:4].isalpha():
            print(f"Skipping '{subfolder}' (does not start with a 4-letter field code).")
            continue

        subfolder_path = os.path.join(main_folder_path, subfolder)
        ris_files = sorted(
            f for f in os.listdir(subfolder_path) if f.lower().endswith(".ris")
        )
        if not ris_files:
            print(f"Warning: No .ris files found in '{subfolder}'. Skipping.")
            continue

        print(f"Processing subfolder {idx}/{len(subfolders)}: {subfolder}...")
        for filename in ris_files:
            subject_area_match = re.match(subject_area_pattern, filename)
            publication_year_match = re.search(publication_year_pattern, filename)
            if not (subject_area_match and publication_year_match):
                print(
                    f"  Skipping '{filename}': expected scopus_<FIELD>_<YEAR>.ris naming."
                )
                continue

            subject_area_code = subject_area_match.group(1)
            publication_year = publication_year_match.group(1)

            with open(
                os.path.join(subfolder_path, filename), "r", encoding="utf-8"
            ) as file:
                lines = file.readlines()

            new_lines = []
            record_processed = 0
            for line in lines:
                new_lines.append(line)
                if line.startswith("ER  -"):
                    new_lines.append(f"SUBJAREA  - {subject_area_code}\n")
                    new_lines.append(f"PUBYEAR  - {publication_year}\n")
                    record_processed += 1
                    total_records_processed += 1
                    if total_records_processed % 1000 == 0:
                        print(f"  {total_records_processed} records processed so far...")

            all_ris_data.extend(new_lines)
            print(f"  Processed {filename}: {record_processed} records.")

    output_filename = os.path.join(
        main_folder_path, "combined_with_subjarea_pubyear.ris"
    )
    with open(output_filename, "w", encoding="utf-8") as output_file:
        output_file.writelines(all_ris_data)

    print(
        f"Merged {total_records_processed} records into: {output_filename}"
    )


def main():
    """Run the interactive Scopus RIS workflow manager."""
    print(
        "===== Scopus Top 1% RIS Download Management & Completeness Audit ====="
    )
    while True:
        main_menu()
        selection = input('Select an option (1-5, or "exit" to quit): ').strip()

        if selection.lower() == "exit":
            print("Exiting the program. Goodbye!")
            break
        if selection == "1":
            inquire_field_year_counts()
        elif selection == "2":
            create_field_subfolders()
        elif selection == "3":
            rename_ris_files()
        elif selection == "4":
            summarize_ris_records()
        elif selection == "5":
            combine_ris_files()
        else:
            print("Invalid selection. Please choose 1, 2, 3, 4, 5, or 'exit'.")


if __name__ == "__main__":
    main()
