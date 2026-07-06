"""
Dork builder — constructs advanced search-engine query strings and direct
platform search links for a subject. This never touches a scraper or a
platform's private API; it only builds URLs a human clicks through
themselves, exactly the way a manual investigator would type them into a
search bar. That keeps it outside anyone's terms of service.
"""

from urllib.parse import quote_plus


def build_dorks(subject_type, value):
    """
    subject_type: one of 'name', 'username', 'email', 'domain', 'phone'
    value: the actual subject string
    Returns a list of {engine, label, query, url} dicts.
    """
    v = value.strip()
    q = quote_plus(v)
    dorks = []

    def add(engine, label, query, url):
        dorks.append({"engine": engine, "label": label, "query": query, "url": url})

    if subject_type == "name":
        add("Google", "Exact name phrase", f'"{v}"', f"https://www.google.com/search?q=%22{q}%22")
        add("Google", "Name + resume/CV", f'"{v}" resume OR CV', f"https://www.google.com/search?q=%22{q}%22+resume+OR+CV")
        add("Google", "Name + LinkedIn", f'"{v}" site:linkedin.com', f"https://www.google.com/search?q=%22{q}%22+site:linkedin.com")
        add("Google", "Name + social profiles", f'"{v}" (site:facebook.com OR site:instagram.com OR site:twitter.com OR site:x.com)',
            f"https://www.google.com/search?q=%22{q}%22+(site:facebook.com+OR+site:instagram.com+OR+site:twitter.com+OR+site:x.com)")
        add("Google", "Name + PDF documents", f'"{v}" filetype:pdf', f"https://www.google.com/search?q=%22{q}%22+filetype:pdf")
        add("Bing", "Exact name phrase", f'"{v}"', f"https://www.bing.com/search?q=%22{q}%22")
        add("DuckDuckGo", "Exact name phrase", f'"{v}"', f"https://duckduckgo.com/?q=%22{q}%22")

    elif subject_type == "username":
        add("Google", "Username across the web", f'"{v}"', f"https://www.google.com/search?q=%22{q}%22")
        add("Google", "Username + platform mentions", f'"{v}" (reddit OR github OR forum OR profile)',
            f"https://www.google.com/search?q=%22{q}%22+(reddit+OR+github+OR+forum+OR+profile)")
        add("Reddit", "User overview", "", f"https://www.reddit.com/user/{quote_plus(v)}")
        add("GitHub", "Profile", "", f"https://github.com/{quote_plus(v)}")
        add("Namechk-style", "Manual cross-check reminder", "", "https://namechk.com/")

    elif subject_type == "email":
        domain = v.split("@")[-1] if "@" in v else ""
        add("Google", "Exact email mentions", f'"{v}"', f"https://www.google.com/search?q=%22{q}%22")
        add("Google", "Email in breach/paste dumps", f'"{v}" (paste OR breach OR leak)',
            f"https://www.google.com/search?q=%22{q}%22+(paste+OR+breach+OR+leak)")
        add("Google", "Email in documents", f'"{v}" filetype:pdf OR filetype:xlsx OR filetype:csv',
            f"https://www.google.com/search?q=%22{q}%22+filetype:pdf+OR+filetype:xlsx+OR+filetype:csv")
        if domain:
            add("Google", "Other addresses at same domain", f'"@{domain}"', f"https://www.google.com/search?q=%22@{quote_plus(domain)}%22")

    elif subject_type == "domain":
        add("Google", "Site-scoped search", f"site:{v}", f"https://www.google.com/search?q=site:{q}")
        add("Google", "Subdomains via search", f"site:*.{v}", f"https://www.google.com/search?q=site:*.{q}")
        add("Google", "Indexed documents", f"site:{v} filetype:pdf OR filetype:docx OR filetype:xlsx",
            f"https://www.google.com/search?q=site:{q}+filetype:pdf+OR+filetype:docx+OR+filetype:xlsx")
        add("crt.sh", "Certificate transparency logs", "", f"https://crt.sh/?q=%25.{quote_plus(v)}")
        add("Wayback Machine", "Historical snapshots", "", f"https://web.archive.org/web/*/{quote_plus(v)}")
        add("Shodan", "Hosts on this domain", "", f"https://www.shodan.io/search?query=hostname:{quote_plus(v)}")
        add("BuiltWith", "Tech stack lookup", "", f"https://builtwith.com/{quote_plus(v)}")

    elif subject_type == "phone":
        add("Google", "Exact number, common formats", f'"{v}"', f"https://www.google.com/search?q=%22{q}%22")
        add("Google", "Number without formatting", f'"{v.replace(" ", "").replace("-", "")}"',
            f"https://www.google.com/search?q=%22{quote_plus(v.replace(' ', '').replace('-', ''))}%22")

    elif subject_type == "image_url":
        # Reverse image search — all three engines accept a public image URL
        # as a query param and do the actual search themselves. This never
        # uploads or hosts the image anywhere; it only works if you already
        # have a public URL to the image (e.g. one you found during
        # investigation, not one sitting on your own disk).
        add("Google Lens", "Reverse image search", "", f"https://lens.google.com/uploadbyurl?url={q}")
        add("Yandex", "Reverse image search", "", f"https://yandex.com/images/search?rpt=imageview&url={q}")
        add("TinEye", "Reverse image search", "", f"https://tineye.com/search?url={q}")

    return dorks
