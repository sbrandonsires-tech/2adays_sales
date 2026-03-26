"""CSV import module — reads existing club lists for enrichment."""

import csv
import logging

logger = logging.getLogger(__name__)

# Expected columns in the existing format
EXISTING_COLUMNS = {
    "Company name", "Sport", "Website", "Email", "Phone", "Facebook", "Twitter",
}


def load_csv(filepath):
    """
    Load a CSV file of club data and normalize it for the pipeline.

    Supports the existing format:
        Company name, Sport, Website, Email, Phone, Facebook, Twitter

    Also handles variations in column naming (case-insensitive).

    Args:
        filepath: Path to the CSV file

    Returns:
        List of club dicts with normalized keys
    """
    clubs = []

    with open(filepath, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        columns = {c.strip().lower(): c.strip() for c in reader.fieldnames or []}

        for row in reader:
            # Normalize the row by stripping whitespace from keys and values
            normalized = {}
            for key, value in row.items():
                normalized[key.strip().lower()] = (value or "").strip()

            club = {
                "name": _get_field(normalized, ["company name", "company", "name", "club", "organization"]),
                "sport": _get_field(normalized, ["sport", "sports"]),
                "website": _get_field(normalized, ["website", "url", "site", "web"]),
                "email": _get_field(normalized, ["email", "e-mail", "contact email"]),
                "phone": _get_field(normalized, ["phone", "telephone", "phone number"]),
                "state": _get_field(normalized, ["state", "st"]),
                "source": "csv_import",
                "snippet": "",
            }

            # Skip rows with no name and no website
            if not club["name"] and not club["website"]:
                continue

            clubs.append(club)

    logger.info("Loaded %d clubs from %s", len(clubs), filepath)
    return clubs


def _get_field(row, possible_keys):
    """Get a field value trying multiple possible column names."""
    for key in possible_keys:
        if key in row and row[key]:
            return row[key]
    return ""
