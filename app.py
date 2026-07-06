#!/usr/bin/env python3
"""
SPY-OSINT-SUITE — a self-hosted OSINT toolkit.

Modules: username search, email OSINT, domain/IP recon, file metadata,
phone intel, and a dork/search-link builder — all tied together through a
case file system so findings accumulate per investigation and export as a
dossier (Markdown or PDF).

Every module here works from public sources only: search engines, DNS,
certificate transparency logs, public breach databases, Shodan's own
index, and metadata embedded in files you provide. Nothing scrapes
authenticated content or bypasses a platform's access controls.
"""

import io
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request, render_template, send_file, g

from modules import username_search, email_osint, domain_recon, file_metadata, phone_intel, dork_builder
import report as report_gen

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "data" / "osint.db"
DB_PATH.parent.mkdir(exist_ok=True)

MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15MB — plenty for images/PDFs, keeps memory sane

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT NOT NULL,
            notes TEXT,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS findings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id INTEGER,
            module TEXT,
            subject TEXT,
            result_json TEXT,
            created_at TEXT,
            FOREIGN KEY (case_id) REFERENCES cases (id)
        );

        CREATE INDEX IF NOT EXISTS idx_findings_case ON findings(case_id);
        """
    )
    conn.commit()
    conn.close()


def log_finding(db, case_id, module, subject, result):
    if not case_id:
        return
    db.execute(
        "INSERT INTO findings (case_id, module, subject, result_json, created_at) VALUES (?, ?, ?, ?, ?)",
        (case_id, module, subject, json.dumps(result), datetime.utcnow().isoformat()),
    )
    db.commit()


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------------------------
# Case management
# ---------------------------------------------------------------------------
@app.route("/api/cases", methods=["GET"])
def api_list_cases():
    db = get_db()
    rows = db.execute("SELECT * FROM cases ORDER BY id DESC").fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/cases", methods=["POST"])
def api_create_case():
    payload = request.json or {}
    label = (payload.get("label") or "").strip()
    notes = (payload.get("notes") or "").strip()
    if not label:
        return jsonify({"ok": False, "error": "Case label required."}), 400

    db = get_db()
    cur = db.execute(
        "INSERT INTO cases (label, notes, created_at) VALUES (?, ?, ?)",
        (label, notes, datetime.utcnow().isoformat()),
    )
    db.commit()
    case = db.execute("SELECT * FROM cases WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify({"ok": True, "case": dict(case)})


@app.route("/api/cases/<int:case_id>", methods=["DELETE"])
def api_delete_case(case_id):
    db = get_db()
    db.execute("DELETE FROM findings WHERE case_id = ?", (case_id,))
    db.execute("DELETE FROM cases WHERE id = ?", (case_id,))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/cases/<int:case_id>/findings", methods=["GET"])
def api_case_findings(case_id):
    db = get_db()
    rows = db.execute(
        "SELECT * FROM findings WHERE case_id = ? ORDER BY id DESC", (case_id,)
    ).fetchall()
    return jsonify([dict(r) for r in rows])


# ---------------------------------------------------------------------------
# Module routes
# ---------------------------------------------------------------------------
@app.route("/api/run/username", methods=["POST"])
def api_run_username():
    payload = request.json or {}
    username = (payload.get("username") or "").strip()
    case_id = payload.get("case_id")
    if not username:
        return jsonify({"ok": False, "error": "Username required."}), 400

    result = username_search.search_username(username)
    db = get_db()
    log_finding(db, case_id, "username_search", username, result)
    return jsonify({"ok": True, "result": result})


@app.route("/api/run/email", methods=["POST"])
def api_run_email():
    payload = request.json or {}
    email = (payload.get("email") or "").strip()
    hibp_key = (payload.get("hibp_api_key") or "").strip() or None
    case_id = payload.get("case_id")
    if not email:
        return jsonify({"ok": False, "error": "Email required."}), 400

    result = email_osint.full_email_osint(email, hibp_api_key=hibp_key)
    db = get_db()
    log_finding(db, case_id, "email_osint", email, result)
    return jsonify({"ok": True, "result": result})


@app.route("/api/run/domain", methods=["POST"])
def api_run_domain():
    payload = request.json or {}
    domain = (payload.get("domain") or "").strip()
    shodan_key = (payload.get("shodan_api_key") or "").strip() or None
    case_id = payload.get("case_id")
    if not domain:
        return jsonify({"ok": False, "error": "Domain required."}), 400

    result = domain_recon.full_domain_recon(domain, shodan_api_key=shodan_key)
    db = get_db()
    log_finding(db, case_id, "domain_recon", domain, result)
    return jsonify({"ok": True, "result": result})


@app.route("/api/run/phone", methods=["POST"])
def api_run_phone():
    payload = request.json or {}
    phone = (payload.get("phone") or "").strip()
    region = (payload.get("region") or "US").strip()
    case_id = payload.get("case_id")
    if not phone:
        return jsonify({"ok": False, "error": "Phone number required."}), 400

    result = phone_intel.analyze_phone(phone, default_region=region)
    db = get_db()
    log_finding(db, case_id, "phone_intel", phone, result)
    return jsonify({"ok": True, "result": result})


@app.route("/api/run/dorks", methods=["POST"])
def api_run_dorks():
    payload = request.json or {}
    subject_type = (payload.get("subject_type") or "").strip()
    value = (payload.get("value") or "").strip()
    case_id = payload.get("case_id")
    if not subject_type or not value:
        return jsonify({"ok": False, "error": "Subject type and value required."}), 400

    result = dork_builder.build_dorks(subject_type, value)
    db = get_db()
    log_finding(db, case_id, "dork_builder", value, {"subject_type": subject_type, "dorks": result})
    return jsonify({"ok": True, "result": result})


@app.route("/api/run/file", methods=["POST"])
def api_run_file():
    if "file" not in request.files:
        return jsonify({"ok": False, "error": "No file uploaded."}), 400
    uploaded = request.files["file"]
    if not uploaded.filename:
        return jsonify({"ok": False, "error": "No file selected."}), 400

    case_id = request.form.get("case_id")
    file_bytes = uploaded.read()
    result = file_metadata.extract_metadata(file_bytes, uploaded.filename)

    db = get_db()
    log_finding(db, case_id, "file_metadata", uploaded.filename, result)
    return jsonify({"ok": True, "result": result})


# ---------------------------------------------------------------------------
# Batch mode — run one module against a list of subjects
# ---------------------------------------------------------------------------
MAX_BATCH_SIZE = 25  # keeps runtime and third-party rate limits sane


def _summarize_username(result):
    automated = result.get("automated", [])
    found = sum(1 for r in automated if r["status"] == "found")
    return f"{found}/{len(automated)} platforms confirmed"


def _summarize_email(result):
    if not result.get("ok"):
        return result.get("error", "failed")
    bits = []
    if result.get("disposable_domain"):
        bits.append("disposable domain")
    hibp = result.get("hibp", {})
    if hibp.get("ok"):
        bits.append("BREACHED" if hibp.get("breached") else "no known breaches")
    if result.get("gravatar", {}).get("has_gravatar"):
        bits.append("has Gravatar")
    return ", ".join(bits) if bits else "no notable signals"


def _summarize_domain(result):
    dns_ok = result.get("dns", {}).get("ok")
    sub_count = result.get("subdomains", {}).get("total_found")
    bits = [f"DNS {'resolved' if dns_ok else 'failed'}"]
    if sub_count is not None:
        bits.append(f"{sub_count} subdomains found")
    return ", ".join(bits)


def _summarize_phone(result):
    if not result.get("ok"):
        return result.get("error", "failed")
    return f"{'valid' if result.get('valid') else 'invalid'} — {result.get('carrier')}, {result.get('line_type')}"


BATCH_SUMMARIZERS = {
    "username": _summarize_username,
    "email": _summarize_email,
    "domain": _summarize_domain,
    "phone": _summarize_phone,
}

BATCH_FINDING_MODULE_NAMES = {
    "username": "username_search",
    "email": "email_osint",
    "domain": "domain_recon",
    "phone": "phone_intel",
}


@app.route("/api/run/batch", methods=["POST"])
def api_run_batch():
    payload = request.json or {}
    module = payload.get("module")
    subjects = payload.get("subjects", [])
    case_id = payload.get("case_id")
    shodan_key = (payload.get("shodan_api_key") or "").strip() or None
    hibp_key = (payload.get("hibp_api_key") or "").strip() or None
    region = (payload.get("region") or "US").strip()

    if module not in BATCH_SUMMARIZERS:
        return jsonify({"ok": False, "error": "Unsupported batch module."}), 400
    subjects = [s.strip() for s in subjects if s.strip()][:MAX_BATCH_SIZE]
    if not subjects:
        return jsonify({"ok": False, "error": "No subjects provided."}), 400

    db = get_db()
    rows = []
    for subject in subjects:
        try:
            if module == "username":
                result = username_search.search_username(subject)
            elif module == "email":
                result = email_osint.full_email_osint(subject, hibp_api_key=hibp_key)
            elif module == "domain":
                result = domain_recon.full_domain_recon(subject, shodan_api_key=shodan_key)
            elif module == "phone":
                result = phone_intel.analyze_phone(subject, default_region=region)

            log_finding(db, case_id, BATCH_FINDING_MODULE_NAMES[module], subject, result)
            rows.append({"subject": subject, "ok": True, "summary": BATCH_SUMMARIZERS[module](result)})
        except Exception as e:
            rows.append({"subject": subject, "ok": False, "summary": f"error: {e}"})

    return jsonify({"ok": True, "module": module, "count": len(rows), "rows": rows})


# ---------------------------------------------------------------------------
# Report export
# ---------------------------------------------------------------------------
@app.route("/api/cases/<int:case_id>/report/<fmt>")
def api_case_report(case_id, fmt):
    db = get_db()
    case = db.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    if not case:
        return jsonify({"ok": False, "error": "Case not found."}), 404
    findings = db.execute(
        "SELECT * FROM findings WHERE case_id = ? ORDER BY id ASC", (case_id,)
    ).fetchall()

    case_dict = dict(case)
    findings_list = [dict(f) for f in findings]
    safe_label = "".join(c if c.isalnum() else "_" for c in case_dict["label"])[:40] or "case"

    if fmt == "md":
        md = report_gen.build_markdown_report(case_dict, findings_list)
        buf = io.BytesIO(md.encode())
        return send_file(buf, mimetype="text/markdown", as_attachment=True,
                          download_name=f"casefile_{safe_label}.md")

    if fmt == "pdf":
        pdf_bytes = report_gen.build_pdf_report(case_dict, findings_list)
        buf = io.BytesIO(pdf_bytes)
        return send_file(buf, mimetype="application/pdf", as_attachment=True,
                          download_name=f"casefile_{safe_label}.pdf")

    return jsonify({"ok": False, "error": "Unsupported report format. Use 'md' or 'pdf'."}), 400


if __name__ == "__main__":
    init_db()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 5001))
    debug = os.environ.get("DEBUG", "1") == "1"
    print("=" * 60)
    print(" SPY-OSINT-SUITE — starting local dashboard")
    print(f" http://{host}:{port}")
    print("=" * 60)
    app.run(host=host, port=port, debug=debug)
else:
    # Imported by a WSGI server (gunicorn, etc.) rather than run directly —
    # __main__ never executes, so the DB has to be initialized here instead.
    init_db()
