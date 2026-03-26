"""Club discovery module — finds club programs via web search and league directories."""

import re
import time
import logging
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .config import (
    SERPAPI_KEY,
    SPORT_DIRECTORIES,
    REGIONS,
    STATE_NAMES,
    REQUEST_HEADERS,
    REQUEST_DELAY_SECONDS,
    REQUEST_TIMEOUT,
    MAX_RETRIES,
)

logger = logging.getLogger(__name__)


def search_google(query, num_results=20):
    """Search Google via SerpAPI and return organic results."""
    if not SERPAPI_KEY:
        logger.warning("No SERPAPI_KEY set — using fallback search via Bing")
        return _search_bing_fallback(query, num_results)

    results = []
    try:
        resp = requests.get(
            "https://serpapi.com/search",
            params={
                "q": query,
                "api_key": SERPAPI_KEY,
                "num": num_results,
                "engine": "google",
            },
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        for item in data.get("organic_results", []):
            results.append({
                "title": item.get("title", ""),
                "url": item.get("link", ""),
                "snippet": item.get("snippet", ""),
            })
    except Exception as e:
        logger.error("SerpAPI search failed: %s", e)
    return results


def _search_bing_fallback(query, num_results=20):
    """Fallback search using Bing scraping when no API key is available."""
    results = []
    try:
        resp = requests.get(
            "https://www.bing.com/search",
            params={"q": query, "count": num_results},
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")
        for li in soup.select("li.b_algo"):
            link_tag = li.select_one("h2 a")
            snippet_tag = li.select_one(".b_caption p")
            if link_tag and link_tag.get("href"):
                results.append({
                    "title": link_tag.get_text(strip=True),
                    "url": link_tag["href"],
                    "snippet": snippet_tag.get_text(strip=True) if snippet_tag else "",
                })
    except Exception as e:
        logger.error("Bing fallback search failed: %s", e)
    return results


def fetch_page(url, retries=MAX_RETRIES):
    """Fetch a webpage with retries and return BeautifulSoup object."""
    for attempt in range(retries):
        try:
            resp = requests.get(
                url,
                headers=REQUEST_HEADERS,
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True,
            )
            resp.raise_for_status()
            return BeautifulSoup(resp.text, "lxml"), resp.status_code
        except requests.exceptions.RequestException as e:
            logger.debug("Fetch attempt %d for %s failed: %s", attempt + 1, url, e)
            if attempt < retries - 1:
                time.sleep(REQUEST_DELAY_SECONDS * (attempt + 1))
    return None, None


def discover_clubs(sport, region=None, states=None, extra_terms=None):
    """
    Discover club programs for a given sport and region.

    Args:
        sport: Sport name (hockey, volleyball, soccer, lacrosse, baseball)
        region: Region name (northeast, southeast, midwest, southwest, west)
        states: Optional list of specific state abbreviations to target
        extra_terms: Optional additional search terms (e.g. league names)

    Returns:
        List of dicts with keys: name, website, sport, state, source
    """
    sport_lower = sport.lower()
    sport_config = SPORT_DIRECTORIES.get(sport_lower, {})
    search_terms = sport_config.get("search_terms", [f"{sport} club program"])
    leagues = sport_config.get("leagues", [])
    associations = sport_config.get("associations", [])

    # Determine target states
    target_states = []
    if states:
        target_states = [s.upper() for s in states]
    elif region:
        target_states = REGIONS.get(region.lower(), [])

    # Build search queries
    queries = []
    state_names = [STATE_NAMES.get(s, s) for s in target_states] if target_states else []

    # Geographic search queries
    for term in search_terms:
        if state_names:
            # Search by individual states for better coverage
            for state_name in state_names:
                queries.append(f"{term} {state_name}")
        elif region:
            queries.append(f"{term} {region}")
        else:
            queries.append(term)

    # League-specific queries
    for league in leagues:
        if state_names:
            for state_name in state_names:
                queries.append(f"{league} clubs {state_name}")
        else:
            queries.append(f"{league} clubs teams")

    # Association directory queries
    for assoc in associations:
        if state_names:
            for state_name in state_names:
                queries.append(f"{assoc} member clubs {state_name}")
        else:
            queries.append(f"{assoc} member clubs directory")

    # Extra terms from user input
    if extra_terms:
        for term in extra_terms:
            queries.append(term)

    # Deduplicate queries
    queries = list(dict.fromkeys(queries))

    logger.info("Running %d search queries for %s clubs", len(queries), sport)

    # Execute searches and collect raw results
    raw_results = []
    for query in queries:
        results = search_google(query, num_results=15)
        raw_results.extend(results)
        time.sleep(REQUEST_DELAY_SECONDS)

    # Deduplicate by domain
    seen_domains = set()
    clubs = []
    for result in raw_results:
        url = result["url"]
        domain = _extract_domain(url)
        if domain in seen_domains:
            continue
        # Skip known non-club domains
        if _is_excluded_domain(domain):
            continue
        seen_domains.add(domain)

        club = {
            "name": _clean_club_name(result["title"], sport),
            "website": _normalize_url(url),
            "sport": sport.title(),
            "state": _guess_state(result["title"] + " " + result["snippet"], target_states),
            "source": "search",
            "snippet": result["snippet"],
        }
        clubs.append(club)

    logger.info("Discovered %d unique clubs for %s", len(clubs), sport)
    return clubs


def _extract_domain(url):
    """Extract the base domain from a URL."""
    parsed = urlparse(url)
    domain = parsed.netloc.lower()
    if domain.startswith("www."):
        domain = domain[4:]
    return domain


def _normalize_url(url):
    """Ensure URL has https:// prefix."""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def _is_excluded_domain(domain):
    """Check if a domain is a known non-club site to skip."""
    excluded = {
        "facebook.com", "twitter.com", "instagram.com", "youtube.com",
        "linkedin.com", "tiktok.com", "reddit.com", "wikipedia.org",
        "yelp.com", "bbb.org", "amazon.com", "ebay.com",
        "google.com", "bing.com", "yahoo.com",
        "maxpreps.com", "espn.com", "si.com", "bleacherreport.com",
        "pinterest.com", "nextdoor.com",
    }
    return any(domain.endswith(ex) for ex in excluded)


def _clean_club_name(title, sport):
    """Attempt to extract a clean club name from a search result title."""
    # Remove common suffixes from search titles
    separators = [" | ", " - ", " – ", " — ", " :: "]
    for sep in separators:
        if sep in title:
            title = title.split(sep)[0]

    # Remove trailing domain-like text
    title = re.sub(r"\s*https?://\S+", "", title)
    title = title.strip()
    return title


def _guess_state(text, target_states):
    """Try to identify the state from text content."""
    text_upper = text.upper()

    # Check for target states first
    for state_abbr in target_states:
        state_name = STATE_NAMES.get(state_abbr, "")
        if state_name.upper() in text_upper or f" {state_abbr} " in f" {text_upper} ":
            return state_abbr

    # Check all states as fallback
    for abbr, name in STATE_NAMES.items():
        if name.upper() in text_upper:
            return abbr
        # Match state abbreviation with word boundaries
        if re.search(rf"\b{abbr}\b", text_upper):
            return abbr

    return ""
