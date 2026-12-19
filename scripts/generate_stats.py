import html
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

USERNAME = os.environ.get("GITHUB_USERNAME", "MENSTRUE")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUTPUT_PATH = "assets/stats.svg"

LANG_COLORS = {
    "Python": "#3572A5",
    "Jupyter Notebook": "#DA5B0B",
    "Kotlin": "#A97BFF",
    "Java": "#b07219",
    "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a",
    "HTML": "#e34c26",
    "CSS": "#663399",
    "C++": "#f34b7d",
    "C": "#555555",
    "Shell": "#89e051",
    "Dockerfile": "#384d54",
    "Dart": "#00B4AB",
    "Go": "#00ADD8",
    "Rust": "#dea584",
    "Other": "#64748b",
}
FALLBACK_COLORS = ["#7aa2f7", "#9ece6a", "#bb9af7", "#e0af68", "#7dcfff", "#f7768e"]


def fetch_json(url: str) -> dict | list:
    headers = {
        "User-Agent": f"{USERNAME}-profile-stats",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_owned_repos(username: str) -> list[dict]:
    repos = []
    for page in range(1, 6):
        url = (
            f"https://api.github.com/users/{username}/repos"
            f"?per_page=100&type=owner&sort=pushed&page={page}"
        )
        batch = fetch_json(url)
        if not isinstance(batch, list) or not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
    return repos


def get_public_commits(username: str) -> str:
    try:
        q = urllib.parse.quote(f"author:{username}")
        data = fetch_json(f"https://api.github.com/search/commits?q={q}")
        if isinstance(data, dict) and "total_count" in data:
            return f"{int(data['total_count']):,}"
    except (urllib.error.URLError, ValueError, KeyError):
        pass
    return "N/A"


def aggregate_languages(non_fork_repos: list[dict]) -> list[tuple[str, float]]:
    totals: dict[str, int] = {}
    for repo in non_fork_repos[:40]:
        lang_url = repo.get("languages_url")
        if not lang_url:
            continue
        try:
            data = fetch_json(lang_url)
        except urllib.error.URLError:
            continue
        if isinstance(data, dict):
            for lang, size in data.items():
                totals[lang] = totals.get(lang, 0) + int(size)

    total_bytes = sum(totals.values())
    if total_bytes <= 0:
        return []

    sorted_langs = sorted(totals.items(), key=lambda item: item[1], reverse=True)
    top = sorted_langs[:5]
    rest = sum(val for _, val in sorted_langs[5:])
    if rest > 0:
        top.append(("Other", rest))

    return [(lang, (size / total_bytes) * 100.0) for lang, size in top]


def render_svg(
    username: str,
    commits: str,
    public_repos: int,
    stars: int,
    followers: int,
    languages: list[tuple[str, float]],
) -> str:
    date_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    font = "ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"

    stat_rows = [
        ("Public Commits (default branches)", commits),
        ("Public Repositories", f"{public_repos:,}"),
        ("Total Stars Earned", f"{stars:,}"),
        ("Followers", f"{followers:,}"),
    ]

    stats_svg = []
    for idx, (label, val) in enumerate(stat_rows):
        y = 76 + idx * 31
        stats_svg.append(
            f'<text x="28" y="{y}" font-family="{font}" font-size="13" fill="#94a3b8">'
            f"{html.escape(label)}</text>"
        )
        stats_svg.append(
            f'<text x="364" y="{y}" text-anchor="end" font-family="{font}" '
            f'font-size="14" font-weight="600" fill="#7aa2f7">{html.escape(val)}</text>'
        )

    bar_width = 394.0
    bar_x = 418.0
    bar_segments = []
    legend_items = []

    if languages:
        cursor = bar_x
        for idx, (lang, pct) in enumerate(languages):
            color = LANG_COLORS.get(lang, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])
            seg_w = (pct / 100.0) * bar_width
            if idx == len(languages) - 1:
                seg_w = max(0.0, (bar_x + bar_width) - cursor)
            bar_segments.append(
                f'<rect x="{cursor:.2f}" y="56" width="{seg_w:.2f}" height="10" fill="{color}" />'
            )
            cursor += seg_w

            col = idx % 2
            row = idx // 2
            lx = 418 + col * 204
            ly = 96 + row * 32
            short_lang = lang if len(lang) <= 16 else lang[:15] + "…"
            legend_items.append(
                f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{color}" />'
                f'<text x="{lx + 17}" y="{ly}" font-family="{font}" font-size="12.5" fill="#e2e8f0">'
                f"{html.escape(short_lang)} "
                f'<tspan fill="#94a3b8">{pct:.1f}%</tspan></text>'
            )
    else:
        bar_segments.append(
            f'<rect x="{bar_x}" y="56" width="{bar_width}" height="10" fill="#1e293b" />'
        )
        legend_items.append(
            f'<text x="418" y="96" font-family="{font}" font-size="12.5" fill="#94a3b8">'
            f"No public language data found.</text>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="214" viewBox="0 0 840 214" role="img" aria-label="GitHub overview and top languages for {html.escape(username)}">
  <defs>
    <clipPath id="bar-clip">
      <rect x="418" y="56" width="394" height="10" rx="5" ry="5" />
    </clipPath>
  </defs>
  <rect x="1" y="1" width="838" height="212" rx="12" ry="12" fill="#0d1117" stroke="#1e293b" stroke-width="1" />
  <line x1="390" y1="24" x2="390" y2="190" stroke="#1e293b" stroke-width="1" />

  <text x="28" y="39" font-family="{font}" font-size="15" font-weight="600" fill="#e2e8f0">GitHub Overview · {html.escape(username)}</text>
  {''.join(stats_svg)}
  <text x="28" y="198" font-family="{font}" font-size="10.5" fill="#64748b">Updated {date_utc} UTC · auto-generated in repo</text>

  <text x="418" y="39" font-family="{font}" font-size="15" font-weight="600" fill="#e2e8f0">Top Languages</text>
  <g clip-path="url(#bar-clip)">
    {''.join(bar_segments)}
  </g>
  {''.join(legend_items)}
  <text x="812" y="198" text-anchor="end" font-family="{font}" font-size="10.5" fill="#64748b">Non-fork public repos (up to 40)</text>
</svg>
"""


def main() -> None:
    profile = fetch_json(f"https://api.github.com/users/{USERNAME}")
    public_repos = int(profile.get("public_repos", 0)) if isinstance(profile, dict) else 0
    followers = int(profile.get("followers", 0)) if isinstance(profile, dict) else 0

    repos = get_owned_repos(USERNAME)
    non_fork_repos = [r for r in repos if not r.get("fork")]
    stars = sum(int(r.get("stargazers_count", 0)) for r in non_fork_repos)

    commits = get_public_commits(USERNAME)
    languages = aggregate_languages(non_fork_repos)

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    svg = render_svg(USERNAME, commits, public_repos, stars, followers, languages)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"Generated {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
