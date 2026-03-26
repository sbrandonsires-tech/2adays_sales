# 2aDays Lead Prospecting Agent

Automated lead discovery and enrichment tool for 2aDays sales team. Finds club sports program directors, enriches contact data, scores leads, and exports Apollo.io-ready CSV files.

## Supported Sports

Hockey, Volleyball, Soccer, Lacrosse, Baseball, Multi-sport

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your API keys (optional but recommended)
```

### Optional API Keys

| Service | Purpose | Free Tier |
|---------|---------|-----------|
| [SerpAPI](https://serpapi.com) | Google search for club discovery | 100 searches/month |
| [Hunter.io](https://hunter.io) | Email enrichment and verification | 25 searches/month |

Without API keys, the agent falls back to Bing search scraping and website-only email extraction.

## Usage

### Basic: Sport + Region

```bash
python prospect.py --sport volleyball --region southeast
```

### Specific States

```bash
python prospect.py --sport hockey --states MA,CT,NH,NY
```

### Enrich an Existing CSV

```bash
python prospect.py --csv existing_clubs.csv --sport soccer
```

### Combined: Discover + Enrich Existing

```bash
python prospect.py --sport soccer --region midwest --csv existing_clubs.csv
```

### Additional Options

```bash
# Target more leads
python prospect.py --sport volleyball --region southeast --min-leads 40

# Preview discovery without enrichment
python prospect.py --sport hockey --states MA,CT --dry-run

# Verbose logging
python prospect.py --sport baseball --region southwest -v

# Custom output directory
python prospect.py --sport lacrosse --region northeast --output-dir ./my_leads

# Extra search terms
python prospect.py --sport hockey --region northeast --extra-terms "EHL teams" "USPHL clubs"
```

## Output

Each run produces two CSV files in `./output/`:

### 1. Enriched Lead List (`leads_[sport]_[date].csv`)

| Column | Description |
|--------|-------------|
| First Name | Contact's first name |
| Last Name | Contact's last name |
| Title | Job title (Club Director, Head Coach, etc.) |
| Company | Club/organization name |
| Sport | Primary sport |
| Website | Club website URL |
| Email | Best email found |
| Phone | Phone number |
| LinkedIn | LinkedIn profile URL |
| State | State abbreviation |
| Priority | High / Medium / Low |
| Recruiting Signal | One-sentence summary of recruiting activity |
| Notes | Data quality flags |

### 2. Apollo Import (`leads_[sport]_[date]_apollo_import.csv`)

Ready to drag-and-drop into Apollo.io. Tags are pre-populated:

- Role tag: "Club Director", "Head Coach", etc.
- Sport tag
- Region/state tag
- "Hot Lead" (for High priority)
- "Cold"

## Lead Scoring

| Priority | Criteria |
|----------|----------|
| **High** | Named contact + direct email + recruiting signal |
| **Medium** | Name found with generic email, or email + signal but no name |
| **Low** | Generic email only, no named contact, or inactive website |

## Existing CSV Format

If importing from an existing list, the expected format is:

```
Company name, Sport, Website, Email, Phone, Facebook, Twitter
```

Column names are matched case-insensitively with common variations supported.

## Architecture

```
prospect.py          — CLI entry point
src/
  config.py          — Configuration, sport directories, constants
  discovery.py       — Club discovery via web search
  enrichment.py      — Contact finding, email extraction, data enrichment
  scoring.py         — Lead scoring (High/Medium/Low)
  csv_import.py      — CSV import and normalization
  output.py          — CSV output generators and summary printer
```

## Recruiting Signals

The agent looks for these indicators that a club is a good 2aDays prospect:

- "College recruiting" or "college placement" pages
- College commitment announcements
- Recruiting education events or seminars
- "Next level" messaging
- Scholarship and NLI mentions
- College showcase participation
