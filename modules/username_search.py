"""
Username search — checks whether a handle is registered across a range of
public platforms.

Two tiers, and this distinction matters:

1. AUTOMATED_SITES — platforms with a stable, server-side signal (a real
   404, or a JSON API that says "not found") that a simple HTTP request can
   read reliably. These get checked automatically.

2. MANUAL_SITES — platforms that JS-render everything client-side or
   actively block unauthenticated/bot traffic (Instagram, X/Twitter,
   Facebook, LinkedIn, TikTok, etc). Trying to "check" these with a plain
   HTTP request just produces false confidence — you'd get a 200 whether
   the user exists or not. Rather than fake a result, this module hands
   back the direct profile URL for a human to check in a browser, which is
   the honest way to use these.

No site here requires bypassing a login wall or scraping authenticated
content — every check is against a page/endpoint that's public with no
account needed.
"""

import concurrent.futures

import requests

USER_AGENT = "Mozilla/5.0 (compatible; spy-osint-suite/1.0; +local-research-tool)"
TIMEOUT = 6

AUTOMATED_SITES = [
    {"site": "GitHub", "url": "https://github.com/{u}", "method": "status"},
    {"site": "GitLab", "url": "https://gitlab.com/{u}", "method": "status"},
    {"site": "Docker Hub", "url": "https://hub.docker.com/v2/users/{u}/", "method": "status"},
    {"site": "PyPI", "url": "https://pypi.org/user/{u}/", "method": "status"},
    {"site": "Medium", "url": "https://medium.com/@{u}", "method": "status"},
    {"site": "DeviantArt", "url": "https://www.deviantart.com/{u}", "method": "status"},
    {"site": "SoundCloud", "url": "https://soundcloud.com/{u}", "method": "status"},
    {"site": "Behance", "url": "https://www.behance.net/{u}", "method": "status"},
    {"site": "Dribbble", "url": "https://dribbble.com/{u}", "method": "status"},
    {"site": "CodePen", "url": "https://codepen.io/{u}", "method": "status"},
    {"site": "Kaggle", "url": "https://www.kaggle.com/{u}", "method": "status"},
    {
        "site": "Keybase",
        "url": "https://keybase.io/_/api/1.0/user/lookup.json?username={u}",
        "method": "keybase_json",
    },
    {
        "site": "Hacker News",
        "url": "https://hacker-news.firebaseio.com/v0/user/{u}.json",
        "method": "json_null",
    },
    {
        "site": "Reddit",
        "url": "https://www.reddit.com/user/{u}/about.json",
        "method": "reddit_json",
    },
    {
        "site": "Steam (custom URL)",
        "url": "https://steamcommunity.com/id/{u}",
        "method": "text_indicator",
        "not_found_text": "The specified profile could not be found",
    },
]

# These platforms JS-render or actively block bot traffic, so an automated
# status check would just be noise. Profile URL is still useful to hand
# back for a manual look.
MANUAL_SITES = [
    {"site": "Instagram", "url": "https://www.instagram.com/{u}/"},
    {"site": "X (Twitter)", "url": "https://x.com/{u}"},
    {"site": "Facebook", "url": "https://www.facebook.com/{u}"},
    {"site": "TikTok", "url": "https://www.tiktok.com/@{u}"},
    {"site": "LinkedIn", "url": "https://www.linkedin.com/in/{u}"},
    {"site": "Pinterest", "url": "https://www.pinterest.com/{u}/"},
    {"site": "Twitch", "url": "https://www.twitch.tv/{u}"},
    {"site": "Telegram", "url": "https://t.me/{u}"},
    {"site": "Spotify", "url": "https://open.spotify.com/user/{u}"},
    {"site": "VK", "url": "https://vk.com/{u}"},
    {"site": "Replit", "url": "https://replit.com/@{u}"},
    {"site": "Product Hunt", "url": "https://www.producthunt.com/@{u}"},
]


def _looks_like_challenge_page(text):
    markers = (
        "Client Challenge", "Just a moment", "Attention Required",
        "cf-browser-verification", "Enable JavaScript and cookies", "captcha",
    )
    snippet = text[:2000]
    return any(marker.lower() in snippet.lower() for marker in markers)


def _check_status(url):
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT, allow_redirects=True)
        if resp.status_code == 404:
            return "not_found"
        if resp.status_code == 200:
            # A 200 status doesn't always mean a real page — WAF/bot-challenge
            # pages (Cloudflare, Fastly, etc.) return 200 too. Trusting that
            # blindly would register as a false "found."
            if _looks_like_challenge_page(resp.text):
                return "unknown"
            return "found"
        return "unknown"
    except requests.RequestException:
        return "error"


def _check_text_indicator(url, not_found_text):
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        if resp.status_code != 200:
            return "unknown"
        return "not_found" if not_found_text in resp.text else "found"
    except requests.RequestException:
        return "error"


def _check_json_null(url):
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        if resp.status_code != 200:
            return "unknown"
        return "not_found" if resp.text.strip() == "null" else "found"
    except requests.RequestException:
        return "error"


def _check_keybase(url):
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        data = resp.json()
        them = data.get("them")
        return "found" if them else "not_found"
    except (requests.RequestException, ValueError):
        return "error"


def _check_reddit(url):
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
        if resp.status_code == 404:
            return "not_found"
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict) and data.get("error") == 404:
                return "not_found"
            return "found"
        return "unknown"
    except (requests.RequestException, ValueError):
        return "error"


CHECKERS = {
    "status": lambda site_url: _check_status(site_url),
    "text_indicator": None,  # handled specially below (needs not_found_text)
    "json_null": lambda site_url: _check_json_null(site_url),
    "keybase_json": lambda site_url: _check_keybase(site_url),
    "reddit_json": lambda site_url: _check_reddit(site_url),
}


def _check_one(site_def, username):
    url = site_def["url"].format(u=username)
    method = site_def["method"]
    if method == "text_indicator":
        status = _check_text_indicator(url, site_def["not_found_text"])
    else:
        status = CHECKERS[method](url)
    return {"site": site_def["site"], "url": url, "status": status}


def search_username(username):
    """
    Returns {automated: [...], manual: [...]}. automated entries have a
    status of found / not_found / unknown / error. manual entries just
    carry the constructed profile URL for the person to check themselves.
    """
    automated_results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(_check_one, s, username): s for s in AUTOMATED_SITES}
        for future in concurrent.futures.as_completed(futures):
            automated_results.append(future.result())

    # keep a stable order matching the source list rather than completion order
    order = {s["site"]: i for i, s in enumerate(AUTOMATED_SITES)}
    automated_results.sort(key=lambda r: order.get(r["site"], 999))

    manual_results = [
        {"site": s["site"], "url": s["url"].format(u=username)} for s in MANUAL_SITES
    ]

    return {"automated": automated_results, "manual": manual_results}
