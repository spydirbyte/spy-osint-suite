"""
Email OSINT — format/domain validation, MX record check, disposable-email
detection, Gravatar existence check, and an optional HaveIBeenPwned breach
lookup (requires the user's own HIBP API key — it's a paid API now, so this
only runs if a key is supplied; the module works fine without one).
"""

import hashlib
import re

import requests
import dns.resolver

TIMEOUT = 10
USER_AGENT = "Mozilla/5.0 (compatible; spy-osint-suite/1.0; +local-research-tool)"

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# A short, commonly-cited list of disposable/temp-mail domains. Not
# exhaustive — treat a "not in this list" result as inconclusive, not proof
# of legitimacy.
DISPOSABLE_DOMAINS = {
    "mailinator.com", "10minutemail.com", "guerrillamail.com", "tempmail.com",
    "temp-mail.org", "yopmail.com", "trashmail.com", "getnada.com",
    "throwawaymail.com", "fakeinbox.com", "sharklasers.com", "maildrop.cc",
    "dispostable.com", "mintemail.com", "mailnesia.com",
}


def validate_format(email):
    return bool(EMAIL_RE.match(email.strip()))


def get_mx_records(domain):
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=TIMEOUT)
        records = sorted(
            [(r.preference, str(r.exchange).rstrip(".")) for r in answers]
        )
        return {"ok": True, "has_mx": True, "records": [f"{pref} {host}" for pref, host in records]}
    except dns.resolver.NoAnswer:
        return {"ok": True, "has_mx": False, "records": []}
    except dns.resolver.NXDOMAIN:
        return {"ok": False, "error": "Domain does not exist."}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def check_gravatar(email):
    """
    Gravatar exposes a public existence check: hash the email, request the
    avatar with d=404, and a 200 means a Gravatar profile exists for that
    address. This is by design a public lookup Gravatar itself offers.
    """
    email_hash = hashlib.md5(email.strip().lower().encode()).hexdigest()
    try:
        resp = requests.get(
            f"https://www.gravatar.com/avatar/{email_hash}",
            params={"d": "404"},
            timeout=TIMEOUT,
        )
        exists = resp.status_code == 200
        return {
            "ok": True,
            "has_gravatar": exists,
            "profile_url": f"https://www.gravatar.com/{email_hash}" if exists else None,
        }
    except requests.RequestException as e:
        return {"ok": False, "error": str(e)}


def check_hibp_breach(email, api_key):
    """Optional — requires the user's own HaveIBeenPwned API key."""
    if not api_key:
        return {"ok": False, "error": "No HIBP API key provided — skipping breach check."}
    try:
        resp = requests.get(
            f"https://haveibeenpwned.com/api/v3/breachedaccount/{email}",
            headers={"hibp-api-key": api_key, "User-Agent": USER_AGENT},
            params={"truncateResponse": "false"},
            timeout=TIMEOUT,
        )
        if resp.status_code == 404:
            return {"ok": True, "breached": False, "breaches": []}
        if resp.status_code == 401:
            return {"ok": False, "error": "Invalid HIBP API key."}
        if not resp.ok:
            return {"ok": False, "error": f"HIBP lookup failed ({resp.status_code})."}
        data = resp.json()
        breaches = [
            {
                "name": b.get("Name"),
                "domain": b.get("Domain"),
                "breach_date": b.get("BreachDate"),
                "data_classes": b.get("DataClasses", []),
            }
            for b in data
        ]
        return {"ok": True, "breached": True, "breaches": breaches}
    except requests.RequestException as e:
        return {"ok": False, "error": str(e)}


def full_email_osint(email, hibp_api_key=None):
    email = email.strip()
    if not validate_format(email):
        return {"ok": False, "error": "That doesn't look like a valid email address."}

    domain = email.split("@")[-1].lower()
    mx = get_mx_records(domain)
    gravatar = check_gravatar(email)
    hibp = check_hibp_breach(email, hibp_api_key)
    is_disposable = domain in DISPOSABLE_DOMAINS

    return {
        "ok": True,
        "email": email,
        "domain": domain,
        "format_valid": True,
        "disposable_domain": is_disposable,
        "mx": mx,
        "gravatar": gravatar,
        "hibp": hibp,
    }
