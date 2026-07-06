"""
File/image metadata extraction — EXIF, GPS, PDF properties, hashes.

Useful both offensively-neutral (investigating a file someone sent you)
and defensively (checking your own outgoing files for accidental GPS/
author leakage before you post or send them — classic OPSEC hygiene).
"""

import hashlib
from io import BytesIO

from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS
from pypdf import PdfReader


def _hashes(file_bytes):
    return {
        "md5": hashlib.md5(file_bytes).hexdigest(),
        "sha1": hashlib.sha1(file_bytes).hexdigest(),
        "sha256": hashlib.sha256(file_bytes).hexdigest(),
    }


def _dms_to_decimal(dms, ref):
    degrees, minutes, seconds = dms
    decimal = float(degrees) + float(minutes) / 60 + float(seconds) / 3600
    if ref in ("S", "W"):
        decimal = -decimal
    return decimal


def extract_image_metadata(file_bytes, filename=""):
    result = {
        "ok": True,
        "filename": filename,
        "file_type": "image",
        "hashes": _hashes(file_bytes),
        "exif": {},
        "gps": None,
        "warnings": [],
    }
    try:
        img = Image.open(BytesIO(file_bytes))
        result["dimensions"] = f"{img.width}x{img.height}"
        result["format"] = img.format

        exif_data = img.getexif()
        if not exif_data:
            result["warnings"].append("No EXIF data found — likely stripped (common on social media re-uploads).")
            return result

        gps_info = {}
        for tag_id, value in exif_data.items():
            tag = TAGS.get(tag_id, tag_id)
            if tag == "GPSInfo":
                try:
                    gps_ifd = exif_data.get_ifd(0x8825)  # GPS IFD pointer tag
                except Exception:
                    gps_ifd = value if isinstance(value, dict) else {}
                for gps_tag_id, gps_value in gps_ifd.items():
                    gps_tag = GPSTAGS.get(gps_tag_id, gps_tag_id)
                    gps_info[gps_tag] = gps_value
            else:
                # Keep it JSON-serializable; some EXIF values are bytes/tuples
                try:
                    if isinstance(value, bytes):
                        value = value.decode(errors="replace")
                    result["exif"][str(tag)] = str(value)
                except Exception:
                    pass

        if gps_info and "GPSLatitude" in gps_info and "GPSLongitude" in gps_info:
            lat = _dms_to_decimal(gps_info["GPSLatitude"], gps_info.get("GPSLatitudeRef", "N"))
            lon = _dms_to_decimal(gps_info["GPSLongitude"], gps_info.get("GPSLongitudeRef", "E"))
            result["gps"] = {"lat": lat, "lon": lon}
        elif gps_info:
            result["warnings"].append("Partial GPS EXIF block found but no usable coordinates.")

        if not result["exif"] and not result["gps"]:
            result["warnings"].append("EXIF block present but empty after parsing.")

    except Exception as e:
        result["ok"] = False
        result["error"] = f"Could not parse image: {e}"

    return result


def extract_pdf_metadata(file_bytes, filename=""):
    result = {
        "ok": True,
        "filename": filename,
        "file_type": "pdf",
        "hashes": _hashes(file_bytes),
        "metadata": {},
        "page_count": 0,
        "warnings": [],
    }
    try:
        reader = PdfReader(BytesIO(file_bytes))
        result["page_count"] = len(reader.pages)
        info = reader.metadata or {}
        for key, value in info.items():
            clean_key = key.lstrip("/")
            result["metadata"][clean_key] = str(value)

        if not result["metadata"]:
            result["warnings"].append("No document metadata found — likely stripped or a scanned/flattened PDF.")

        if reader.is_encrypted:
            result["warnings"].append("PDF is encrypted; metadata may be incomplete.")

    except Exception as e:
        result["ok"] = False
        result["error"] = f"Could not parse PDF: {e}"

    return result


def extract_metadata(file_bytes, filename):
    """Dispatch to the right extractor based on file extension."""
    lower = filename.lower()
    if lower.endswith((".jpg", ".jpeg", ".png", ".tiff", ".webp", ".heic")):
        return extract_image_metadata(file_bytes, filename)
    if lower.endswith(".pdf"):
        return extract_pdf_metadata(file_bytes, filename)
    return {
        "ok": False,
        "filename": filename,
        "error": "Unsupported file type. Supported: JPG, PNG, TIFF, WEBP, PDF.",
        "hashes": _hashes(file_bytes),
    }
