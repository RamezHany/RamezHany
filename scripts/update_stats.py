"""Regenerate assets/stats.svg and assets/langs.svg from live GitHub data.

Runs in GitHub Actions (see .github/workflows/main.yml) and locally.
Stdlib only. Uses GITHUB_TOKEN when available for higher API rate limits.
Fails loudly: no output file is written unless every input was fetched and
validated successfully.
"""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date

USER = "RamezHany"
BG, BORDER, TITLE, TEXT, ACCENT, MUTED = "02122E", "25406B", "7FB0FF", "E6E8ED", "2E7CFF", "8A94A6"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', sans-serif"
LANG_COLORS = {
    "TypeScript": "3178c6", "JavaScript": "f1e05a", "HTML": "e34c26",
    "CSS": "563d7c", "Shell": "89e051", "Python": "3572A5", "PHP": "4F5D95",
    "C++": "f34b7d", "Java": "b07219", "Go": "00ADD8", "Rust": "dea584",
}
RETRIES = 3


class UnavailableRepo(RuntimeError):
    """A per-repository endpoint is permanently gone (404 or 451)."""


def fetch(url, accept="application/vnd.github+json"):
    """Return an open HTTP response, retrying transient failures with backoff."""
    headers = {"User-Agent": "Mozilla/5.0", "Accept": accept}
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    for attempt in range(1, RETRIES + 1):
        req = urllib.request.Request(url, headers=headers)
        try:
            return urllib.request.urlopen(req, timeout=30)
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 451):
                raise UnavailableRepo(f"HTTP {exc.code} fetching {url}") from exc
            # Retry rate limits and server errors, but not other client errors.
            if 400 <= exc.code < 500 and exc.code != 429:
                raise RuntimeError(f"HTTP {exc.code} fetching {url}") from exc
            if attempt == RETRIES:
                raise RuntimeError(f"HTTP {exc.code} fetching {url} after {RETRIES} attempts") from exc
            print(f"fetch failed ({exc.code}), retry {attempt}/{RETRIES - 1}: {url}")
        except urllib.error.URLError as exc:
            if attempt == RETRIES:
                raise RuntimeError(f"cannot fetch {url}: {exc.reason}") from exc
            print(f"fetch error, retry {attempt}/{RETRIES - 1}: {url} ({exc.reason})")
        time.sleep(2 ** (attempt - 1))
    raise RuntimeError(f"cannot fetch {url}")


def fetch_json(url):
    return json.load(fetch(url))


def fetch_all_pages(url):
    """Fetch every page of a list endpoint (100 items per page)."""
    items, page = [], 1
    while True:
        sep = "&" if "?" in url else "?"
        batch = fetch_json(f"{url}{sep}per_page=100&page={page}")
        items.extend(batch)
        if len(batch) < 100:
            return items
        page += 1


def commit_is_users(commit):
    return any(
        (commit.get(role) or {}).get("login") == USER
        for role in ("author", "committer")
    )


def fork_is_worked_on(repo):
    """True when USER has commits in this fork.

    Merged work shows up as authored commits on the default branch.
    Unmerged work lives on feature branches: a branch counts only when it
    carries commits ahead of the parent's default branch authored by USER,
    so branches inherited untouched from the parent never qualify.
    """
    full = repo["full_name"]
    authored = fetch_json(
        f"https://api.github.com/repos/{full}/commits?author={USER}&per_page=1"
    )
    if authored:
        return True
    parent = fetch_json(f"https://api.github.com/repos/{full}").get("parent")
    if not parent:
        return False
    parent_full = parent["full_name"]
    parent_heads = {
        b["commit"]["sha"]
        for b in fetch_all_pages(f"https://api.github.com/repos/{parent_full}/branches")
    }
    for branch in fetch_all_pages(f"https://api.github.com/repos/{full}/branches"):
        if branch["commit"]["sha"] in parent_heads:
            continue  # inherited branch, untouched in the fork
        spec = urllib.parse.quote(
            f"{parent['default_branch']}...{USER}:{branch['name']}", safe="/.:"
        )
        try:
            comparison = fetch_json(
                f"https://api.github.com/repos/{parent_full}/compare/{spec}"
            )
        except UnavailableRepo:
            continue  # branch vanished or shares no history with the parent
        if any(commit_is_users(c) for c in comparison.get("commits", [])):
            return True
    return False


def parse_count(raw, label):
    """Validate a scraped/API count before it can reach a public file."""
    value = int(str(raw).replace(",", ""))
    if value <= 0:
        raise ValueError(f"{label} is not plausible: {value}")
    return value


def contributions(year):
    html = fetch(
        f"https://github.com/users/{USER}/contributions?from={year}-01-01&to={year}-12-31",
        "text/html",
    ).read().decode("utf-8", "ignore")
    m = re.search(r"([\d,]+)\s+contributions?\s+in\s+" + str(year), html)
    if not m:
        raise RuntimeError(f"could not parse the {year} contribution count from GitHub HTML")
    return parse_count(m.group(1), f"contributions in {year}")


def card_open(w, h):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">'
        f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="6" fill="#{BG}" stroke="#{BORDER}"/>'
    )


def build_stats_card(year, current, previous, commits, user):
    rows = [
        (f"Contributions in {year}", f"{current:,}", True),
        (f"Contributions in {year - 1}", f"{previous:,}", False),
        ("Total Commits", f"{commits:,}", False),
        ("Public Repositories", str(user["public_repos"]), False),
        ("On GitHub Since", user["created_at"][:4], False),
    ]
    s = [card_open(495, 195)]
    s.append(f'<text x="25" y="32" font-family="{FONT}" font-size="16" font-weight="600" fill="#{TITLE}">Ramez Hany&#8217;s GitHub Stats</text>')
    y = 66
    for label, val, hot in rows:
        color = ACCENT if hot else TEXT
        s.append(f'<circle cx="30" cy="{y-4}" r="4" fill="#{ACCENT}"/>')
        s.append(f'<text x="45" y="{y}" font-family="{FONT}" font-size="13" font-weight="{"700" if hot else "400"}" fill="#{color}">{label}</text>')
        s.append(f'<text x="470" y="{y}" font-family="{FONT}" font-size="13" font-weight="700" fill="#{color}" text-anchor="end">{val}</text>')
        y += 26
    s.append("</svg>")
    return "".join(s), rows


def build_langs_card(langs):
    s = [card_open(495, 185)]
    s.append(f'<text x="25" y="32" font-family="{FONT}" font-size="16" font-weight="600" fill="#{TITLE}">Most Used Languages</text>')
    bar_x, bar_w, bar_y = 25, 445, 52
    x = float(bar_x)
    for name, pct in langs:
        color = LANG_COLORS.get(name, "8A94A6")
        w = bar_w * pct / 100.0
        s.append(f'<rect x="{x:.1f}" y="{bar_y}" width="{w:.1f}" height="10" fill="#{color}"/>')
        x += w
    for i, (name, pct) in enumerate(langs):
        col, row = i % 2, i // 2
        lx, yy = 25 + col * 225, 90 + row * 30
        color = LANG_COLORS.get(name, "8A94A6")
        s.append(f'<circle cx="{lx+4}" cy="{yy-4}" r="5" fill="#{color}"/>')
        s.append(f'<text x="{lx+16}" y="{yy}" font-family="{FONT}" font-size="12.5" fill="#{TEXT}">{name}</text>')
        s.append(f'<text x="{lx+150}" y="{yy}" font-family="{FONT}" font-size="12.5" fill="#{MUTED}">{pct}%</text>')
    s.append("</svg>")
    return "".join(s)



def mikrotik_downloads(readme):
    """Refresh the MikroTik CHR total-download marker in the README.

    Total = Docker Hub pulls (public API) + GHCR total downloads (public
    package page; GitHub has no public API for package download counts).
    On any failure the published number is kept and a warning is printed,
    so a registry hiccup never blocks the stats cards.
    """
    try:
        docker = int(json.load(fetch(
            "https://hub.docker.com/v2/repositories/ramezhany1/mikrotik-chr-containerized/",
            "application/json"))["pull_count"])
        html = fetch(
            "https://github.com/RamezHany/Mikrotik-CHR-Containerized/pkgs/container/mikrotik-chr-containerized",
            "text/html").read().decode("utf-8", "ignore")
        m = re.search(r'Total downloads</span>\s*<h3 title="([\d,]+)"', html)
        if not m:
            raise RuntimeError("could not parse GHCR total downloads")
        ghcr = int(m.group(1).replace(",", ""))
        if docker <= 0 or ghcr <= 0:
            raise ValueError(f"implausible counts docker={docker} ghcr={ghcr}")
        total = docker + ghcr
        existing = re.search(r"<b>([\d,]+) total downloads</b>", readme)
        if existing and int(existing.group(1).replace(",", "")) > total:
            raise RuntimeError(f"new total {total} below published {existing.group(1)}")
        line = (
            f"<b>{total:,} total downloads</b> across "
            f'<a href="https://hub.docker.com/r/ramezhany1/mikrotik-chr-containerized">Docker Hub</a> and '
            f'<a href="https://github.com/RamezHany/Mikrotik-CHR-Containerized/pkgs/container/mikrotik-chr-containerized">GHCR</a>'
        )
        updated, n = re.subn(
            r"(<!-- mikrotik-downloads:start -->).*?(<!-- mikrotik-downloads:end -->)",
            rf"\g<1>{line}\g<2>", readme, flags=re.DOTALL)
        if n != 1:
            raise RuntimeError("mikrotik-downloads markers not found in README")
        print(f"mikrotik downloads: total={total}")
        return updated
    except Exception as exc:
        print(f"WARNING: mikrotik download count not refreshed: {exc}")
        return readme


def main():
    year = date.today().year
    user = json.load(fetch(f"https://api.github.com/users/{USER}"))
    repos = json.load(fetch(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner"))
    commits = parse_count(
        json.load(fetch(f"https://api.github.com/search/commits?q=author:{USER}"))["total_count"],
        "total commits",
    )
    parse_count(user["public_repos"], "public repositories")
    current = contributions(year)
    previous = contributions(year - 1)

    # Languages cover his own repositories plus forks he actually committed
    # to; a fork he never touched is excluded.
    agg = Counter()
    failures = []
    for repo in repos:
        try:
            if repo["fork"] and not fork_is_worked_on(repo):
                print(f"excluding untouched fork {repo['full_name']}")
                continue
            agg.update(json.load(fetch(repo["languages_url"])))
        except UnavailableRepo as exc:
            # The repo is gone or taken down: log it, but do not block stats.
            print(f"skipping unavailable repository {repo['full_name']}: {exc}")
        except Exception as exc:
            failures.append(f"{repo['full_name']}: {exc}")
    if failures:
        raise RuntimeError("language API failures:\n  " + "\n  ".join(failures))

    total = sum(agg.values()) or 1
    langs = [(name, round(b / total * 100, 1)) for name, b in agg.most_common(5)]
    rest = round(100 - sum(p for _, p in langs), 1)
    if rest > 0:
        langs.append(("Other", rest))

    # Build everything before writing: a failure must never leave partial output.
    stats_svg, rows = build_stats_card(year, current, previous, commits, user)
    langs_svg = build_langs_card(langs)
    floored = f"{current // 100 * 100:,}"
    readme_path = "README.md"
    with open(readme_path, encoding="utf-8") as fh:
        readme = fh.read()
    updated = re.sub(
        r"<b>[\d,]+\+ contributions in \d{4}</b>",
        f"<b>{floored}+ contributions in {year}</b>",
        readme,
    )
    updated = mikrotik_downloads(updated)

    os.makedirs("assets", exist_ok=True)
    with open("assets/stats.svg", "w", encoding="utf-8") as fh:
        fh.write(stats_svg)
    with open("assets/langs.svg", "w", encoding="utf-8") as fh:
        fh.write(langs_svg)
    if updated != readme:
        with open(readme_path, "w", encoding="utf-8") as fh:
            fh.write(updated)
        print("proof line updated:", floored)

    print("cards regenerated:", rows[0], "| langs:", langs)


if __name__ == "__main__":
    main()
