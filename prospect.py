#!/usr/bin/env python3
"""
2aDays Lead Prospecting Agent — CLI Entry Point

Discovers, enriches, scores, and exports club program leads
for Apollo.io import and sales outreach.

Usage:
    python prospect.py --sport volleyball --region southeast
    python prospect.py --sport hockey --states MA,CT,NH
    python prospect.py --sport soccer --region midwest --csv existing_list.csv
    python prospect.py --csv clubs.csv
"""

import argparse
import csv
import logging
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from src.config import SPORT_DIRECTORIES, REGIONS
from src.discovery import discover_clubs
from src.enrichment import enrich_clubs
from src.scoring import score_leads
from src.csv_import import load_csv
from src.output import write_enriched_csv, write_apollo_csv, print_summary


def parse_args():
    parser = argparse.ArgumentParser(
        description="2aDays Lead Prospecting Agent — find and enrich club program leads",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python prospect.py --sport volleyball --region southeast
  python prospect.py --sport hockey --states MA,CT,NH --min-leads 40
  python prospect.py --sport soccer --region midwest --csv existing_clubs.csv
  python prospect.py --csv clubs.csv --sport baseball
        """,
    )
    parser.add_argument(
        "--sport",
        type=str,
        choices=list(SPORT_DIRECTORIES.keys()) + ["multi"],
        help="Target sport (hockey, volleyball, soccer, lacrosse, baseball, multi)",
    )
    parser.add_argument(
        "--region",
        type=str,
        choices=list(REGIONS.keys()),
        help="Geographic region (northeast, southeast, midwest, southwest, west)",
    )
    parser.add_argument(
        "--states",
        type=str,
        help="Comma-separated state abbreviations (e.g. FL,GA,SC,NC)",
    )
    parser.add_argument(
        "--csv",
        type=str,
        help="Path to existing CSV file with club data to enrich",
    )
    parser.add_argument(
        "--min-leads",
        type=int,
        default=20,
        help="Minimum number of leads to target (default: 20)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="Output directory for CSV files (default: ./output)",
    )
    parser.add_argument(
        "--extra-terms",
        type=str,
        nargs="*",
        help="Additional search terms to include in discovery",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run discovery only — skip enrichment and output",
    )

    args = parser.parse_args()

    # Validation
    if not args.csv and not args.sport:
        parser.error("--sport is required when not importing from --csv")

    if not args.csv and not args.region and not args.states:
        parser.error("--region or --states is required when not importing from --csv")

    return args


def setup_logging(verbose=False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def main():
    args = parse_args()
    setup_logging(args.verbose)
    logger = logging.getLogger("prospect")

    sport = args.sport or "multi"
    region = args.region or ""
    states = [s.strip().upper() for s in args.states.split(",")] if args.states else []

    # --- Step 1: Discover or load clubs ---
    clubs = []

    if args.csv:
        logger.info("Loading clubs from CSV: %s", args.csv)
        csv_clubs = load_csv(args.csv)
        clubs.extend(csv_clubs)

        # Infer sport from CSV data if not specified
        if sport == "multi" and csv_clubs:
            sports_found = set(c.get("sport", "").lower() for c in csv_clubs if c.get("sport"))
            if len(sports_found) == 1:
                sport = sports_found.pop()
                logger.info("Inferred sport from CSV: %s", sport)

    if args.sport and args.sport != "multi" and (args.region or args.states):
        logger.info("Discovering %s clubs in %s", sport, region or ", ".join(states))
        discovered = discover_clubs(
            sport=sport,
            region=region,
            states=states,
            extra_terms=args.extra_terms,
        )
        clubs.extend(discovered)

    # Deduplicate by website domain
    clubs = _deduplicate_clubs(clubs)

    logger.info("Total clubs to process: %d", len(clubs))

    if len(clubs) < args.min_leads:
        logger.warning(
            "Only found %d clubs (target: %d). Consider broadening search.",
            len(clubs), args.min_leads,
        )

    if args.dry_run:
        print(f"\n[Dry Run] Discovered {len(clubs)} clubs:")
        for i, club in enumerate(clubs, 1):
            print(f"  {i}. {club['name']} — {club.get('website', 'N/A')} ({club.get('state', '?')})")
        return

    # --- Step 2 & 3: Enrich clubs with contact data ---
    logger.info("Starting enrichment for %d clubs...", len(clubs))

    def progress(current, total):
        pct = int(current / total * 100)
        bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
        print(f"\r  Enriching: [{bar}] {current}/{total} ({pct}%)", end="", flush=True)

    enriched = enrich_clubs(clubs, progress_callback=progress)
    print()  # Newline after progress bar

    # --- Step 4: Score leads ---
    logger.info("Scoring leads...")
    scored = score_leads(enriched)

    # Sort: High first, then Medium, then Low
    priority_order = {"High": 0, "Medium": 1, "Low": 2}
    scored.sort(key=lambda l: priority_order.get(l.get("priority", "Low"), 3))

    # --- Step 5: Output ---
    enriched_path = write_enriched_csv(scored, sport, output_dir=args.output_dir)
    apollo_path = write_apollo_csv(scored, sport, region=region, output_dir=args.output_dir)

    # Print summary
    print_summary(scored, sport, enriched_path, apollo_path)


def _deduplicate_clubs(clubs):
    """Remove duplicate clubs based on website domain."""
    seen = set()
    unique = []
    for club in clubs:
        website = club.get("website", "").lower().rstrip("/")
        # Normalize domain
        domain = website.replace("https://", "").replace("http://", "").replace("www.", "")
        if domain and domain in seen:
            continue
        if domain:
            seen.add(domain)
        unique.append(club)
    return unique


if __name__ == "__main__":
    main()
