"""Configuration and constants for the 2aDays Lead Prospecting Agent."""

import os
from dotenv import load_dotenv

load_dotenv()

SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")
HUNTER_API_KEY = os.getenv("HUNTER_API_KEY", "")

# Supported sports and their league/association directories
SPORT_DIRECTORIES = {
    "hockey": {
        "leagues": ["EHL", "USPHL", "NAHL", "NA3HL", "NCDC"],
        "associations": ["USA Hockey"],
        "search_terms": [
            "youth hockey club",
            "junior hockey program",
            "AAA hockey club",
            "travel hockey organization",
        ],
    },
    "volleyball": {
        "leagues": [],
        "associations": ["USA Volleyball", "USAV", "AAU Volleyball"],
        "search_terms": [
            "club volleyball program",
            "USAV volleyball club",
            "junior volleyball club",
            "travel volleyball organization",
        ],
    },
    "soccer": {
        "leagues": ["ECNL", "MLS NEXT", "GA"],
        "associations": ["US Club Soccer", "US Youth Soccer", "ECNL"],
        "search_terms": [
            "club soccer program",
            "travel soccer club",
            "ECNL soccer club",
            "youth soccer academy",
        ],
    },
    "lacrosse": {
        "leagues": [],
        "associations": ["US Lacrosse", "NLF"],
        "search_terms": [
            "club lacrosse program",
            "travel lacrosse club",
            "youth lacrosse organization",
        ],
    },
    "baseball": {
        "leagues": ["Perfect Game", "WWBA"],
        "associations": ["USSSA Baseball", "USA Baseball", "Travel Ball"],
        "search_terms": [
            "travel baseball club",
            "AAU baseball program",
            "youth baseball organization",
            "select baseball club",
        ],
    },
}

# US regions for geographic targeting
REGIONS = {
    "northeast": ["CT", "ME", "MA", "NH", "NJ", "NY", "PA", "RI", "VT"],
    "southeast": ["AL", "FL", "GA", "KY", "MS", "NC", "SC", "TN", "VA", "WV"],
    "midwest": ["IL", "IN", "IA", "KS", "MI", "MN", "MO", "NE", "ND", "OH", "SD", "WI"],
    "southwest": ["AZ", "NM", "OK", "TX"],
    "west": ["AK", "CA", "CO", "HI", "ID", "MT", "NV", "OR", "UT", "WA", "WY"],
}

# State name mappings
STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
    "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming",
}

# Recruiting signal keywords to look for on club websites
RECRUITING_SIGNALS = [
    "college recruiting",
    "college placement",
    "college commitment",
    "committed to",
    "college bound",
    "next level",
    "recruiting education",
    "recruiting seminar",
    "college showcase",
    "recruiting process",
    "college coaches",
    "D1", "D2", "D3", "NAIA",
    "Division I", "Division II", "Division III",
    "scholarship",
    "college signing",
    "national letter of intent",
    "NLI",
    "committed athletes",
    "alumni placements",
]

# Title keywords for identifying decision-makers
DECISION_MAKER_TITLES = [
    "club director",
    "executive director",
    "president",
    "founder",
    "owner",
    "general manager",
    "director of operations",
    "head coach",
    "director of coaching",
    "technical director",
    "recruiting coordinator",
]

# Titles to exclude
EXCLUDED_TITLES = [
    "assistant coach",
    "team manager",
    "volunteer",
    "team parent",
    "team mom",
    "team dad",
    "treasurer",
    "secretary",
]

# Request headers for web scraping
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

# Rate limiting
REQUEST_DELAY_SECONDS = 2
MAX_RETRIES = 3
REQUEST_TIMEOUT = 15
