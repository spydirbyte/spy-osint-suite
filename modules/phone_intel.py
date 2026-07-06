"""
Phone number intel — offline metadata only.

Deliberately does NOT attempt reverse lookup of a subscriber's identity.
phonenumbers (Google's libphonenumber port) gives carrier, line type,
region, and timezone from the number's structure itself — the same public
numbering-plan data a telecom uses, not a people-search / data-broker
result. That's the ethical line this module holds: metadata about a
number, never an attempt to attach it to a real person without their
involvement.
"""

import phonenumbers
from phonenumbers import carrier, geocoder, timezone as pn_timezone


LINE_TYPE_LABELS = {
    phonenumbers.PhoneNumberType.FIXED_LINE: "Fixed line",
    phonenumbers.PhoneNumberType.MOBILE: "Mobile",
    phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "Fixed line or mobile",
    phonenumbers.PhoneNumberType.TOLL_FREE: "Toll-free",
    phonenumbers.PhoneNumberType.PREMIUM_RATE: "Premium rate",
    phonenumbers.PhoneNumberType.SHARED_COST: "Shared cost",
    phonenumbers.PhoneNumberType.VOIP: "VoIP",
    phonenumbers.PhoneNumberType.PERSONAL_NUMBER: "Personal number",
    phonenumbers.PhoneNumberType.PAGER: "Pager",
    phonenumbers.PhoneNumberType.UAN: "UAN",
    phonenumbers.PhoneNumberType.VOICEMAIL: "Voicemail",
    phonenumbers.PhoneNumberType.UNKNOWN: "Unknown",
}


def analyze_phone(raw_number, default_region="US"):
    """
    Parse a phone number and return public numbering-plan metadata.
    raw_number should include a country code (e.g. +1 555 555 5555) when
    possible; default_region is used only as a fallback for numbers
    written without a country code.
    """
    try:
        parsed = phonenumbers.parse(raw_number, default_region)
    except phonenumbers.NumberParseException as e:
        return {"ok": False, "error": f"Could not parse number: {e}"}

    valid = phonenumbers.is_valid_number(parsed)
    possible = phonenumbers.is_possible_number(parsed)
    num_type = phonenumbers.number_type(parsed)
    zones = pn_timezone.time_zones_for_number(parsed)

    return {
        "ok": True,
        "input": raw_number,
        "e164": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164),
        "international": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL),
        "national": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL),
        "valid": valid,
        "possible": possible,
        "country_code": parsed.country_code,
        "region": geocoder.description_for_number(parsed, "en") or "Unknown",
        "carrier": carrier.name_for_number(parsed, "en") or "Unknown / not carrier-mapped",
        "line_type": LINE_TYPE_LABELS.get(num_type, "Unknown"),
        "timezones": list(zones) if zones else [],
    }
