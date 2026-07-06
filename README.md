```
   ██████╗ ██████╗ ██╗   ██╗      ██████╗ ███████╗██╗███╗   ██╗████████╗
   ██╔══██╗██╔══██╗╚██╗ ██╔╝     ██╔═══██╗██╔════╝██║████╗  ██║╚══██╔══╝
   ███████╗██████╔╝ ╚████╔╝█████╗██║   ██║███████╗██║██╔██╗ ██║   ██║
   ╚════██║██╔═══╝   ╚██╔╝ ╚════╝██║   ██║╚════██║██║██║╚██╗██║   ██║
   ███████║██║        ██║        ╚██████╔╝███████║██║██║ ╚████║   ██║
   ╚══════╝╚═╝        ╚═╝         ╚═════╝ ╚══════╝╚═╝╚═╝  ╚═══╝   ╚═╝
                       S U I T E  —  C A S E  F I L E  E D I T I O N
```

**A self-hosted OSINT investigation toolkit.** Six modules, one case file
system: run a username, email, domain, phone number, or file through the
suite, and every finding gets logged to the active case automatically —
then export the whole thing as a dossier when you're done.

![Python](https://img.shields.io/badge/python-3.9%2B-2b2620?style=flat-square&labelColor=0b0a08)
![Flask](https://img.shields.io/badge/flask-3.0-2b2620?style=flat-square&labelColor=0b0a08)
![License](https://img.shields.io/badge/license-MIT-a8873c?style=flat-square&labelColor=0b0a08)

---

### Modules

| Module | What it does | Sources |
|---|---|---|
| **Username Search** | Checks a handle across ~15 platforms with a reliable server-side "exists / doesn't" signal (GitHub, GitLab, Keybase, Reddit, Hacker News, Steam, and more), plus hands back direct profile links for platforms that JS-render or block bots (Instagram, X, TikTok, LinkedIn...) | Public profile pages / public APIs |
| **Email OSINT** | Format validation, MX record check, disposable-address detection, Gravatar existence check, optional HaveIBeenPwned breach lookup | DNS, Gravatar, HIBP (your own API key) |
| **Domain / IP Recon** | WHOIS via RDAP, full DNS record set, subdomain discovery via certificate transparency logs, IP geolocation, optional Shodan host lookup | RDAP, DNS, crt.sh, ip-api.com, Shodan (your own key) |
| **File Metadata** | EXIF/GPS extraction from images, PDF document properties, file hashes (MD5/SHA1/SHA256) | Local file parsing — nothing leaves your machine for this one |
| **Phone Intel** | Carrier, line type, region, timezone — from the number's own structure, offline, via Google's libphonenumber | Public numbering-plan data, no network call |
| **Dork Builder** | Generates ready-to-click advanced search operators and platform search links for a name, username, email, domain, phone number, or a public image URL (reverse image search via Google Lens / Yandex / TinEye) | Just URL construction — no scraping |

Every module output gets logged to whichever case is active, and the
**Case Report** tab compiles everything into a Markdown or PDF dossier.
**Batch Mode** runs Username/Email/Domain/Phone against a list of up to 25
subjects at once, logging each result individually to the case.

### Scope — read this before you run it

This is a **read-only OSINT toolkit** built entirely on public sources:
search engines, DNS, certificate transparency logs, breach databases, a
number's own public structure, and metadata embedded in files you provide
yourself. A few deliberate lines this project holds:

- **No reverse phone/email-to-identity lookups.** The phone module gives
  you carrier/region/line-type — the same public numbering-plan data a
  telecom uses — never an attempt to attach a number to a real person.
  That kind of lookup requires paid people-search/data-broker access and
  sits in genuinely gray territory; this tool doesn't go there.
- **No people-search broker integration.** No Spokeo/Whitepages-style
  scraping, no aggregation of someone's home address, relatives, or
  financial history. That's the pattern that turns "investigation tool"
  into "doxxing tool," and it's out of scope on purpose.
- **No bypassing authentication or JS-rendering hacks to force a result**
  out of platforms that don't want to be automated. Where a check can't be
  done honestly, the tool hands you the link instead of faking a result.
- **The dork builder never scrapes** — it constructs search URLs a human
  clicks through themselves, exactly how a manual investigator would type
  them into a search bar.

Use this for legitimate security research, due diligence, journalism,
authorized investigations, or checking your own digital footprint. Respect
the terms of service of every platform a dork or username check touches.

### Setup

**Option A — plain Python venv**

```bash
git clone https://github.com/spydirbyte/spy-osint-suite.git
cd spy-osint-suite
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python3 app.py
```

**Option B — Docker**

```bash
git clone https://github.com/spydirbyte/spy-osint-suite.git
cd spy-osint-suite
docker compose up --build
```

The container binds to `127.0.0.1:5001` on the host by default — same
"reachable only from this machine" posture as the venv option, not exposed
to your network. Case data persists in `./data` on the host via a mounted
volume, so `docker compose down` / `up` again won't lose your cases. Edit
the port line in `docker-compose.yml` if you deliberately want it reachable
from other devices on your LAN.

Either way, open **http://127.0.0.1:5001**. Create a case, pick a module
from the left nav, run it — findings log to the case ledger on the right
automatically. Shodan and HIBP API keys are optional (each module works
without them, just with less enrichment) and are only held in the browser
for the session, same as the other tools in this suite.

### Structure

```
.
├── app.py                    # Flask backend, case management, route wiring
├── modules/
│   ├── username_search.py
│   ├── email_osint.py
│   ├── domain_recon.py
│   ├── file_metadata.py
│   ├── phone_intel.py
│   └── dork_builder.py
├── report.py                  # Markdown + PDF dossier compiler
├── templates/
│   └── index.html
├── static/
│   ├── style.css               # dossier / case-file theme
│   └── app.js
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── data/                        # created at runtime, gitignored
```

### Known limitations (worth knowing before you rely on this)

- **Username checks aren't infallible.** Platforms change their anti-bot
  measures constantly — a "not found" or "found" result is a strong
  signal, not a certainty. Cross-check anything that matters.
- **Automated checks are hardened against WAF/challenge pages**
  (Cloudflare, Fastly, etc. sometimes return a 200-status challenge page
  instead of the real response) but can't eliminate false results entirely
  — that's inherent to querying live third-party sites.
- **crt.sh and ip-api.com are free tiers** and may rate-limit under heavy
  use; give it a moment between domain scans if you're running several.

### Open cases (roadmap)

- **Breach timeline** — chart HIBP results across a case's logged emails
  over time
- **Case tagging/sharing** — export a case as a portable bundle another
  analyst can import

Forks and pull requests welcome.

### License

MIT — see [LICENSE](LICENSE).
