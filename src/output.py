"""CSV output generators — enriched lead list and Apollo-ready import."""

import csv
import os
import logging
from datetime import date

logger = logging.getLogger(__name__)

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output")


def write_enriched_csv(leads, sport, output_dir=None):
    """
    Write the full enriched lead list CSV.

    Format: First Name, Last Name, Title, Company, Sport, Website, Email,
            Phone, LinkedIn, State, Priority, Recruiting Signal, Notes

    Args:
        leads: List of scored, enriched lead dicts
        sport: Sport name for the filename
        output_dir: Optional output directory override

    Returns:
        Path to the written CSV file
    """
    out_dir = output_dir or OUTPUT_DIR
    os.makedirs(out_dir, exist_ok=True)

    today = date.today().strftime("%Y%m%d")
    filename = f"leads_{sport.lower()}_{today}.csv"
    filepath = os.path.join(out_dir, filename)

    fieldnames = [
        "First Name", "Last Name", "Title", "Company", "Sport",
        "Website", "Email", "Phone", "LinkedIn", "State",
        "Priority", "Recruiting Signal", "Notes",
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        seen_emails = set()
        for lead in leads:
            email = lead.get("email", "")
            # Skip duplicate emails
            if email and email in seen_emails:
                continue
            if email:
                seen_emails.add(email)

            writer.writerow({
                "First Name": lead.get("first_name", ""),
                "Last Name": lead.get("last_name", ""),
                "Title": lead.get("title", ""),
                "Company": lead.get("name", ""),
                "Sport": lead.get("sport", sport.title()),
                "Website": lead.get("website", ""),
                "Email": email,
                "Phone": lead.get("phone", ""),
                "LinkedIn": lead.get("linkedin", ""),
                "State": lead.get("state", ""),
                "Priority": lead.get("priority", "Low"),
                "Recruiting Signal": lead.get("recruiting_signal", ""),
                "Notes": lead.get("notes", ""),
            })

    logger.info("Wrote enriched CSV: %s", filepath)
    return filepath


def write_apollo_csv(leads, sport, region="", output_dir=None):
    """
    Write the Apollo-ready import CSV.

    Format: First Name, Last Name, Title, Company, Email, Phone,
            Website, LinkedIn, Tags

    Tags format: "Club Director", "[Sport]", "[Region]", "Cold"

    Args:
        leads: List of scored, enriched lead dicts
        sport: Sport name for filename and tags
        region: Region name for tags
        output_dir: Optional output directory override

    Returns:
        Path to the written CSV file
    """
    out_dir = output_dir or OUTPUT_DIR
    os.makedirs(out_dir, exist_ok=True)

    today = date.today().strftime("%Y%m%d")
    filename = f"leads_{sport.lower()}_{today}_apollo_import.csv"
    filepath = os.path.join(out_dir, filename)

    fieldnames = [
        "First Name", "Last Name", "Title", "Company",
        "Email", "Phone", "Website", "LinkedIn", "Tags",
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        seen_emails = set()
        for lead in leads:
            email = lead.get("email", "")
            if email and email in seen_emails:
                continue
            if email:
                seen_emails.add(email)

            # Build tags
            tags = _build_tags(lead, sport, region)

            writer.writerow({
                "First Name": lead.get("first_name", ""),
                "Last Name": lead.get("last_name", ""),
                "Title": lead.get("title", ""),
                "Company": lead.get("name", ""),
                "Email": email,
                "Phone": lead.get("phone", ""),
                "Website": lead.get("website", ""),
                "LinkedIn": lead.get("linkedin", ""),
                "Tags": tags,
            })

    logger.info("Wrote Apollo import CSV: %s", filepath)
    return filepath


def _build_tags(lead, sport, region):
    """Build comma-separated tag string for Apollo import."""
    tags = []

    # Add title-based tag
    title = lead.get("title", "").lower()
    if "director" in title:
        tags.append("Club Director")
    elif "coach" in title:
        tags.append("Head Coach")
    elif "coordinator" in title:
        tags.append("Recruiting Coordinator")
    else:
        tags.append("Club Director")  # Default tag

    # Sport tag
    tags.append(sport.title())

    # Region/state tag
    if region:
        tags.append(region.title())
    elif lead.get("state"):
        tags.append(lead["state"])

    # Priority tag
    priority = lead.get("priority", "")
    if priority == "High":
        tags.append("Hot Lead")
    tags.append("Cold")

    return ", ".join(tags)


def print_summary(leads, sport, enriched_path, apollo_path):
    """Print a human-readable summary of the prospecting run."""
    total = len(leads)
    high = [l for l in leads if l.get("priority") == "High"]
    medium = [l for l in leads if l.get("priority") == "Medium"]
    low = [l for l in leads if l.get("priority") == "Low"]

    print("\n" + "=" * 60)
    print(f"  2aDays Lead Prospecting — {sport.title()} Summary")
    print("=" * 60)
    print(f"\n  Total leads found: {total}")
    print(f"  High priority:     {len(high)}")
    print(f"  Medium priority:   {len(medium)}")
    print(f"  Low priority:      {len(low)}")

    if high:
        print(f"\n  Top {min(5, len(high))} High Priority Leads:")
        print("  " + "-" * 50)
        for lead in high[:5]:
            name = f"{lead.get('first_name', '')} {lead.get('last_name', '')}".strip() or "Unknown"
            company = lead.get("name", "Unknown")
            signal = lead.get("recruiting_signal", "N/A")
            print(f"  • {name} @ {company}")
            print(f"    Signal: {signal}")
            print()

    # Data gaps
    gaps = []
    no_email = sum(1 for l in leads if not l.get("email"))
    generic_email = sum(1 for l in leads if "Generic email" in l.get("notes", ""))
    no_name = sum(1 for l in leads if not l.get("first_name"))
    inactive = sum(1 for l in leads if "Website inactive" in l.get("notes", ""))

    if no_email:
        gaps.append(f"{no_email} leads missing email")
    if generic_email:
        gaps.append(f"{generic_email} leads with generic email (need verification)")
    if no_name:
        gaps.append(f"{no_name} leads missing contact name")
    if inactive:
        gaps.append(f"{inactive} leads with inactive websites")

    if gaps:
        print("  Data Gaps (intern follow-up needed):")
        print("  " + "-" * 50)
        for gap in gaps:
            print(f"  ⚠ {gap}")

    print(f"\n  Output files:")
    print(f"  • Enriched: {enriched_path}")
    print(f"  • Apollo:   {apollo_path}")
    print("=" * 60 + "\n")
