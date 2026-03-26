"""Lead scoring module — assigns High/Medium/Low priority to each lead."""

import logging

logger = logging.getLogger(__name__)


def score_lead(lead):
    """
    Score a single lead and return priority level.

    Scoring criteria:
      High   = named contact + direct email + recruiting signal present
      Medium = name found but only general email, OR no clear recruiting signal
      Low    = info@ only, no named contact, or very small/uncertain program

    Args:
        lead: Enriched lead dict

    Returns:
        str: "High", "Medium", or "Low"
    """
    has_name = bool(lead.get("first_name") and lead.get("last_name"))
    has_email = bool(lead.get("email"))
    has_direct_email = has_email and not _is_generic(lead["email"])
    has_recruiting_signal = bool(lead.get("recruiting_signal"))
    has_title = bool(lead.get("title"))
    site_inactive = "Website inactive" in lead.get("notes", "")

    # Site inactive is an automatic Low
    if site_inactive:
        return "Low"

    # High: named contact + direct email + recruiting signal
    if has_name and has_direct_email and has_recruiting_signal:
        return "High"

    # High: named contact with title + direct email (even without signal)
    if has_name and has_title and has_direct_email:
        return "High"

    # Medium: name found but generic email, or name + email but no signal
    if has_name and has_email:
        return "Medium"

    # Medium: generic email but has recruiting signal
    if has_email and has_recruiting_signal:
        return "Medium"

    # Low: everything else
    return "Low"


def score_leads(leads):
    """
    Score a list of leads and add Priority field.

    Args:
        leads: List of enriched lead dicts

    Returns:
        List of leads with 'priority' field added
    """
    counts = {"High": 0, "Medium": 0, "Low": 0}

    for lead in leads:
        priority = score_lead(lead)
        lead["priority"] = priority
        counts[priority] += 1

    logger.info(
        "Scoring complete — High: %d, Medium: %d, Low: %d",
        counts["High"], counts["Medium"], counts["Low"],
    )
    return leads


def _is_generic(email):
    """Check if email is a generic role address."""
    generic_prefixes = [
        "info@", "admin@", "contact@", "office@", "hello@",
        "support@", "general@", "inquiries@", "register@",
        "registration@", "signup@",
    ]
    email_lower = email.lower()
    return any(email_lower.startswith(p) for p in generic_prefixes)
