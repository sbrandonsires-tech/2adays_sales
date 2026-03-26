"""Contact finding and data enrichment module."""

import re
import time
import logging
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .config import (
    HUNTER_API_KEY,
    RECRUITING_SIGNALS,
    DECISION_MAKER_TITLES,
    EXCLUDED_TITLES,
    REQUEST_HEADERS,
    REQUEST_DELAY_SECONDS,
    REQUEST_TIMEOUT,
    MAX_RETRIES,
)
from .discovery import fetch_page, search_google

logger = logging.getLogger(__name__)


def enrich_club(club):
    """
    Enrich a single club record with contact and recruiting data.

    Args:
        club: Dict with at least 'name', 'website', 'sport'

    Returns:
        Enriched club dict with additional fields:
        first_name, last_name, title, email, phone, linkedin,
        recruiting_signal, notes
    """
    enriched = {
        **club,
        "first_name": "",
        "last_name": "",
        "title": "",
        "email": "",
        "phone": "",
        "linkedin": "",
        "recruiting_signal": "",
        "notes": "",
    }

    website = club.get("website", "")
    if not website:
        enriched["notes"] = "No website found"
        return enriched

    # Step 1: Scrape the club website for contact info and recruiting signals
    site_data = _scrape_club_site(website)

    if site_data.get("site_error"):
        enriched["notes"] = "Website inactive — verify program still running"

    # Step 2: Find the decision-maker contact
    contact = _find_decision_maker(site_data, club)
    enriched["first_name"] = contact.get("first_name", "")
    enriched["last_name"] = contact.get("last_name", "")
    enriched["title"] = contact.get("title", "")
    enriched["email"] = contact.get("email", "")
    enriched["phone"] = contact.get("phone", "")

    # Step 3: Try Hunter.io for email enrichment if we have a domain but no email
    if not enriched["email"] and website:
        hunter_result = _hunter_lookup(website)
        if hunter_result:
            enriched["email"] = hunter_result.get("email", enriched["email"])
            if not enriched["first_name"] and hunter_result.get("first_name"):
                enriched["first_name"] = hunter_result["first_name"]
                enriched["last_name"] = hunter_result.get("last_name", "")
                enriched["title"] = hunter_result.get("title", "")

    # Flag generic emails
    if enriched["email"] and _is_generic_email(enriched["email"]):
        enriched["notes"] = _append_note(
            enriched["notes"],
            "Generic email — verify before sending",
        )

    # Step 4: Check for recruiting signals
    recruiting_signal = _detect_recruiting_signals(site_data)
    enriched["recruiting_signal"] = recruiting_signal

    # Step 5: Try to find LinkedIn profile
    if enriched["first_name"] and enriched["last_name"]:
        enriched["linkedin"] = _search_linkedin(
            enriched["first_name"],
            enriched["last_name"],
            club["name"],
        )

    # Step 6: Update phone from site data if not found yet
    if not enriched["phone"] and site_data.get("phones"):
        enriched["phone"] = site_data["phones"][0]

    # Update state if found from site
    if not enriched.get("state") and site_data.get("state"):
        enriched["state"] = site_data["state"]

    return enriched


def enrich_clubs(clubs, progress_callback=None):
    """
    Enrich a list of clubs with contact and recruiting data.

    Args:
        clubs: List of club dicts
        progress_callback: Optional callable(current, total) for progress

    Returns:
        List of enriched club dicts
    """
    enriched = []
    total = len(clubs)
    for i, club in enumerate(clubs):
        logger.info("Enriching %d/%d: %s", i + 1, total, club.get("name", "Unknown"))
        if progress_callback:
            progress_callback(i + 1, total)
        result = enrich_club(club)
        enriched.append(result)
        time.sleep(REQUEST_DELAY_SECONDS)
    return enriched


def _scrape_club_site(website):
    """Scrape a club website for contact info, staff pages, and content."""
    data = {
        "emails": [],
        "phones": [],
        "staff": [],
        "page_text": "",
        "site_error": False,
        "state": "",
    }

    soup, status = fetch_page(website)
    if not soup:
        data["site_error"] = True
        return data

    page_text = soup.get_text(separator=" ", strip=True)
    data["page_text"] = page_text

    # Extract emails from homepage
    data["emails"].extend(_extract_emails(page_text))
    data["phones"].extend(_extract_phones(page_text))

    # Look for staff/about/contact pages
    staff_urls = _find_subpages(soup, website, ["staff", "about", "contact", "coaches", "leadership", "team", "directors"])

    for url in staff_urls[:5]:  # Limit to 5 subpages
        time.sleep(REQUEST_DELAY_SECONDS)
        sub_soup, _ = fetch_page(url)
        if sub_soup:
            sub_text = sub_soup.get_text(separator=" ", strip=True)
            data["page_text"] += " " + sub_text
            data["emails"].extend(_extract_emails(sub_text))
            data["phones"].extend(_extract_phones(sub_text))
            data["staff"].extend(_extract_staff(sub_soup))

    # Deduplicate
    data["emails"] = list(dict.fromkeys(data["emails"]))
    data["phones"] = list(dict.fromkeys(data["phones"]))

    return data


def _find_subpages(soup, base_url, keywords):
    """Find links to staff/about/contact subpages."""
    urls = []
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].lower()
        text = a_tag.get_text(strip=True).lower()
        combined = href + " " + text
        if any(kw in combined for kw in keywords):
            full_url = urljoin(base_url, a_tag["href"])
            # Only follow links on the same domain
            if urlparse(full_url).netloc == urlparse(base_url).netloc:
                urls.append(full_url)
    return list(dict.fromkeys(urls))


def _extract_emails(text):
    """Extract email addresses from text."""
    pattern = r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
    emails = re.findall(pattern, text)
    # Filter out image/file extensions mistaken for emails
    filtered = [
        e for e in emails
        if not e.lower().endswith((".png", ".jpg", ".gif", ".svg", ".css", ".js"))
    ]
    return filtered


def _extract_phones(text):
    """Extract US phone numbers from text."""
    patterns = [
        r"\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}",
        r"\+?1[\s.\-]?\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}",
    ]
    phones = []
    for pattern in patterns:
        for match in re.findall(pattern, text):
            cleaned = re.sub(r"[^\d]", "", match)
            if len(cleaned) == 10:
                formatted = f"({cleaned[:3]}) {cleaned[3:6]}-{cleaned[6:]}"
                phones.append(formatted)
            elif len(cleaned) == 11 and cleaned.startswith("1"):
                formatted = f"({cleaned[1:4]}) {cleaned[4:7]}-{cleaned[7:]}"
                phones.append(formatted)
    return phones


def _extract_staff(soup):
    """Extract staff member info from a page's HTML structure."""
    staff = []

    # Common patterns: staff cards, team listings
    card_selectors = [
        ".staff-member", ".team-member", ".coach", ".staff",
        "[class*='staff']", "[class*='coach']", "[class*='director']",
    ]

    for selector in card_selectors:
        for card in soup.select(selector):
            name = ""
            title = ""

            # Try common sub-elements
            name_el = card.select_one("h2, h3, h4, .name, [class*='name']")
            title_el = card.select_one(".title, .position, .role, [class*='title'], [class*='role']")

            if name_el:
                name = name_el.get_text(strip=True)
            if title_el:
                title = title_el.get_text(strip=True)

            if name:
                email = ""
                email_el = card.select_one("a[href^='mailto:']")
                if email_el:
                    email = email_el["href"].replace("mailto:", "").strip()

                staff.append({"name": name, "title": title, "email": email})

    return staff


def _find_decision_maker(site_data, club):
    """Identify the best decision-maker contact from scraped data."""
    contact = {"first_name": "", "last_name": "", "title": "", "email": ""}

    # Check extracted staff for decision-makers
    best_match = None
    best_rank = 999

    for person in site_data.get("staff", []):
        title_lower = person.get("title", "").lower()

        # Skip excluded titles
        if any(exc in title_lower for exc in EXCLUDED_TITLES):
            continue

        # Rank by decision-maker title priority
        for rank, dm_title in enumerate(DECISION_MAKER_TITLES):
            if dm_title in title_lower and rank < best_rank:
                best_rank = rank
                best_match = person
                break

    if best_match:
        parts = _split_name(best_match.get("name", ""))
        contact["first_name"] = parts[0]
        contact["last_name"] = parts[1]
        contact["title"] = best_match.get("title", "")
        contact["email"] = best_match.get("email", "")

    # If no staff match, try to find a director/coach from the page text
    if not contact["first_name"]:
        text_contact = _find_contact_in_text(site_data.get("page_text", ""))
        if text_contact:
            contact.update(text_contact)

    # If we have a name but no email, pick the best email from the site
    if contact["first_name"] and not contact["email"] and site_data.get("emails"):
        contact["email"] = _pick_best_email(
            site_data["emails"],
            contact["first_name"],
            contact["last_name"],
        )
    elif not contact["email"] and site_data.get("emails"):
        contact["email"] = site_data["emails"][0]

    return contact


def _find_contact_in_text(text):
    """Try to find a named contact with a title in page text."""
    for title_keyword in DECISION_MAKER_TITLES:
        # Pattern: "Title: First Last" or "First Last, Title"
        patterns = [
            rf"(?i){title_keyword}\s*[:\-–]\s*([A-Z][a-z]+)\s+([A-Z][a-z]+)",
            rf"(?i)([A-Z][a-z]+)\s+([A-Z][a-z]+)\s*[,\-–]\s*{title_keyword}",
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return {
                    "first_name": match.group(1),
                    "last_name": match.group(2),
                    "title": title_keyword.title(),
                    "email": "",
                }
    return None


def _split_name(full_name):
    """Split a full name into (first, last)."""
    parts = full_name.strip().split()
    if len(parts) >= 2:
        return parts[0], " ".join(parts[1:])
    elif len(parts) == 1:
        return parts[0], ""
    return "", ""


def _pick_best_email(emails, first_name, last_name):
    """Pick the email most likely to belong to the named person."""
    first_lower = first_name.lower()
    last_lower = last_name.lower()

    # Prefer emails containing the person's name
    for email in emails:
        local = email.split("@")[0].lower()
        if first_lower in local or last_lower in local:
            return email

    # Then prefer non-generic emails
    for email in emails:
        if not _is_generic_email(email):
            return email

    # Return first available
    return emails[0] if emails else ""


def _is_generic_email(email):
    """Check if an email is a generic role address."""
    generic_prefixes = [
        "info@", "admin@", "contact@", "office@", "hello@",
        "support@", "general@", "inquiries@", "inquire@",
        "register@", "registration@", "signup@",
    ]
    email_lower = email.lower()
    return any(email_lower.startswith(prefix) for prefix in generic_prefixes)


def _hunter_lookup(website):
    """Use Hunter.io API to find email contacts at a domain."""
    if not HUNTER_API_KEY:
        return None

    domain = urlparse(website).netloc
    if domain.startswith("www."):
        domain = domain[4:]

    try:
        resp = requests.get(
            "https://api.hunter.io/v2/domain-search",
            params={
                "domain": domain,
                "api_key": HUNTER_API_KEY,
                "limit": 5,
            },
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()

        emails = data.get("data", {}).get("emails", [])
        # Find the best contact — prioritize decision-maker titles
        for email_entry in emails:
            position = (email_entry.get("position") or "").lower()
            if any(t in position for t in DECISION_MAKER_TITLES):
                return {
                    "email": email_entry.get("value", ""),
                    "first_name": email_entry.get("first_name", ""),
                    "last_name": email_entry.get("last_name", ""),
                    "title": email_entry.get("position", ""),
                }

        # Return first email if no title match
        if emails:
            first = emails[0]
            return {
                "email": first.get("value", ""),
                "first_name": first.get("first_name", ""),
                "last_name": first.get("last_name", ""),
                "title": first.get("position", ""),
            }
    except Exception as e:
        logger.debug("Hunter.io lookup failed for %s: %s", website, e)

    return None


def _search_linkedin(first_name, last_name, company):
    """Search for a person's LinkedIn profile URL."""
    query = f'site:linkedin.com/in "{first_name} {last_name}" "{company}"'
    results = search_google(query, num_results=3)

    for result in results:
        url = result.get("url", "")
        if "linkedin.com/in/" in url:
            return url

    return ""


def _detect_recruiting_signals(site_data):
    """Check page content for recruiting-related signals."""
    text = site_data.get("page_text", "").lower()
    signals_found = []

    for signal in RECRUITING_SIGNALS:
        if signal.lower() in text:
            signals_found.append(signal)

    if not signals_found:
        return ""

    # Summarize the strongest signals
    if any(s in ["college placement", "college recruiting", "recruiting education"] for s in signals_found):
        return f"Active recruiting program — mentions: {', '.join(signals_found[:3])}"
    elif any(s in ["committed to", "college commitment", "national letter of intent", "NLI"] for s in signals_found):
        return f"Posts college commitments — mentions: {', '.join(signals_found[:3])}"
    elif any(s in ["next level", "scholarship"] for s in signals_found):
        return f"Recruiting-aware messaging — mentions: {', '.join(signals_found[:3])}"
    else:
        return f"Recruiting signals detected: {', '.join(signals_found[:3])}"


def _append_note(existing, new_note):
    """Append a note to existing notes."""
    if existing:
        return f"{existing}; {new_note}"
    return new_note
