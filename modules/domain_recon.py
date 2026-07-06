"""
Domain / IP recon — WHOIS (via RDAP), DNS records, subdomain discovery via
certificate transparency logs, IP geolocation, and optional Shodan host
lookup. Every source here is a public registry or log that's designed to
be queried this way (RDAP is the IETF-standard successor to WHOIS; crt.sh
mirrors publicly-broadcast Certificate Transparency logs) — nothing here
touches the target's own infrastructure directly except a standard DNS
resolution, which is the same lookup any browser does to load the site.
"""

import socket

import requests
import dns.resolver

TIMEOUT = 10
USER_AGENT = "Mozilla/5.0 (compatible; spy-osint-suite/1.0; +local-research-tool)"


def get_whois_rdap(domain):
    """RDAP lookup via the public rdap.org bootstrap redirector."""
    try:
        resp = requests.get(f"https://rdap.org/domain/{domain}", timeout=TIMEOUT,
                             headers={"User-Agent": USER_AGENT})
        if resp.status_code == 404:
            return {"ok": False, "error": "No RDAP record found for this domain."}
        if not resp.ok:
            return {"ok": False, "error": f"RDAP lookup failed ({resp.status_code})."}
        data = resp.json()

        events = {e.get("eventAction"): e.get("eventDate") for e in data.get("events", [])}
        registrar = None
        for entity in data.get("entities", []):
            if "registrar" in entity.get("roles", []):
                vcard = entity.get("vcardArray", [None, []])[1]
                for field in vcard:
                    if field[0] == "fn":
                        registrar = field[3]

        return {
            "ok": True,
            "domain": data.get("ldhName", domain),
            "status": data.get("status", []),
            "registrar": registrar or "Unknown",
            "registered": events.get("registration"),
            "last_changed": events.get("last changed"),
            "expires": events.get("expiration"),
            "nameservers": [ns.get("ldhName") for ns in data.get("nameservers", [])],
        }
    except requests.RequestException as e:
        return {"ok": False, "error": f"Network error: {e}"}
    except ValueError:
        return {"ok": False, "error": "RDAP response was not valid JSON."}


def get_dns_records(domain):
    record_types = ["A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA"]
    results = {}
    for rtype in record_types:
        try:
            answers = dns.resolver.resolve(domain, rtype, lifetime=TIMEOUT)
            results[rtype] = [str(r).strip() for r in answers]
        except dns.resolver.NoAnswer:
            results[rtype] = []
        except dns.resolver.NXDOMAIN:
            return {"ok": False, "error": f"{domain} does not exist (NXDOMAIN)."}
        except Exception:
            results[rtype] = []
    return {"ok": True, "records": results}


def get_subdomains_crtsh(domain, limit=200):
    """
    Certificate Transparency log search via crt.sh. Every TLS cert issued
    for a domain (and its subdomains) gets logged publicly by design — this
    just reads that public log, it doesn't probe the subdomains themselves.
    """
    try:
        resp = requests.get(
            "https://crt.sh/",
            params={"q": f"%.{domain}", "output": "json"},
            timeout=20,
            headers={"User-Agent": USER_AGENT},
        )
        if not resp.ok:
            return {"ok": False, "error": f"crt.sh lookup failed ({resp.status_code})."}
        data = resp.json()
        names = set()
        for entry in data:
            for name in entry.get("name_value", "").split("\n"):
                name = name.strip().lower()
                if name and not name.startswith("*."):
                    names.add(name)
                elif name.startswith("*."):
                    names.add(name[2:])
        sorted_names = sorted(names)[:limit]
        return {"ok": True, "subdomains": sorted_names, "total_found": len(names)}
    except requests.RequestException as e:
        return {"ok": False, "error": f"Network error: {e}"}
    except ValueError:
        return {"ok": False, "error": "crt.sh response was not valid JSON (it may be rate-limiting)."}


def get_ip_geolocation(ip_or_domain):
    """Resolve a domain to an IP if needed, then geolocate via ip-api.com (free tier)."""
    try:
        ip = ip_or_domain
        try:
            socket.inet_aton(ip_or_domain)
        except OSError:
            ip = socket.gethostbyname(ip_or_domain)

        resp = requests.get(f"http://ip-api.com/json/{ip}", timeout=TIMEOUT)
        data = resp.json()
        if data.get("status") != "success":
            return {"ok": False, "error": data.get("message", "Geolocation lookup failed.")}
        return {
            "ok": True,
            "ip": ip,
            "country": data.get("country"),
            "region": data.get("regionName"),
            "city": data.get("city"),
            "lat": data.get("lat"),
            "lon": data.get("lon"),
            "isp": data.get("isp"),
            "org": data.get("org"),
            "as": data.get("as"),
        }
    except (socket.gaierror, requests.RequestException, ValueError) as e:
        return {"ok": False, "error": f"Could not resolve/geolocate: {e}"}


def get_shodan_host(ip, api_key):
    """Optional — reuses the same Shodan host lookup pattern as spy-recon-mapper."""
    if not api_key:
        return {"ok": False, "error": "No Shodan API key provided — skipping."}
    try:
        resp = requests.get(f"https://api.shodan.io/shodan/host/{ip}",
                             params={"key": api_key}, timeout=TIMEOUT)
        if resp.status_code == 404:
            return {"ok": False, "error": "No Shodan data indexed for this host."}
        if not resp.ok:
            return {"ok": False, "error": f"Shodan lookup failed ({resp.status_code})."}
        data = resp.json()
        return {
            "ok": True,
            "ports": data.get("ports", []),
            "hostnames": data.get("hostnames", []),
            "org": data.get("org"),
            "os": data.get("os"),
            "vulns": list(data.get("vulns", {}).keys()) if data.get("vulns") else [],
        }
    except requests.RequestException as e:
        return {"ok": False, "error": f"Network error: {e}"}


def full_domain_recon(domain, shodan_api_key=None):
    domain = domain.strip().lower().replace("https://", "").replace("http://", "").rstrip("/")
    whois = get_whois_rdap(domain)
    dns_records = get_dns_records(domain)
    subdomains = get_subdomains_crtsh(domain)
    geo = get_ip_geolocation(domain)
    shodan_data = None
    if shodan_api_key and geo.get("ok"):
        shodan_data = get_shodan_host(geo["ip"], shodan_api_key)

    return {
        "domain": domain,
        "whois": whois,
        "dns": dns_records,
        "subdomains": subdomains,
        "geolocation": geo,
        "shodan": shodan_data,
    }
