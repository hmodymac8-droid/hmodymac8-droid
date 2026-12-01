"""Draws the profile README cards as SVG files, using public GitHub data only.

Usage: python scripts/make_cards.py <username> <output folder>
Needs the GitHub CLI (gh), signed in or with GH_TOKEN set.
"""
import json
import subprocess
import sys
import textwrap
import unicodedata
from pathlib import Path
from xml.sax.saxutils import escape

FEATURED = [
    "PC-Butler",
    "yomi-manga-manhwa-reader",
    "Megabonk-ModHub",
    "Megabonk-QuestTracker",
    "confconv",
    "SilenceAutoMute",
]

BG, GOLD, TEXT, BORDER = "#0d1117", "#FFD700", "#c9d1d9", "#30363d"
FALLBACK = "#8b949e"
STAR = (
    "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 "
    "2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79"
    "l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z"
)

QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection { totalCommitContributions }
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER,
                 privacy: PUBLIC, isFork: false) {
      pageInfo { hasNextPage endCursor }
      nodes {
        name
        description
        stargazerCount
        forkCount
        primaryLanguage { name color }
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def fetch(login):
    user, repos, cursor = None, [], None
    while True:
        cmd = ["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"login={login}"]
        if cursor:
            cmd += ["-f", f"cursor={cursor}"]
        out = subprocess.run(cmd, check=True, capture_output=True, encoding="utf-8").stdout
        user = json.loads(out)["data"]["user"]
        repos += user["repositories"]["nodes"]
        page = user["repositories"]["pageInfo"]
        if not page["hasNextPage"]:
            return user, repos
        cursor = page["endCursor"]


def frame(width, height, title, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title, {chr(34): "&quot;"})}">\n'
        "<style>text{font-family:'Segoe UI',Ubuntu,'Helvetica Neue',sans-serif}"
        f".h{{font-size:18px;font-weight:600;fill:{GOLD}}}"
        f".t{{font-size:13px;fill:{TEXT}}}.s{{font-size:12px;fill:{TEXT}}}"
        f".v{{font-size:14px;font-weight:700;fill:{TEXT}}}</style>\n"
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="4.5" '
        f'fill="{BG}" stroke="{BORDER}"/>\n{body}\n</svg>\n'
    )


def display_width(text):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def wrap(text, width=54, max_lines=3):
    lines = textwrap.wrap(text, width - (display_width(text[:width]) - len(text[:width])))
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][: width - 3].rstrip(" ,.") + "..."
    return lines


def repo_card(repo):
    parts = [f'<text x="25" y="33" class="h">{escape(repo["name"])}</text>']
    for i, line in enumerate(wrap(repo["description"] or "No description yet")):
        parts.append(f'<text x="25" y="{57 + i * 18}" class="t">{escape(line)}</text>')
    x, y = 25, 122
    lang = repo["primaryLanguage"]
    if lang:
        parts.append(f'<circle cx="{x + 6}" cy="{y - 4}" r="6" fill="{lang["color"] or FALLBACK}"/>')
        parts.append(f'<text x="{x + 18}" y="{y}" class="s">{escape(lang["name"])}</text>')
        x += 18 + len(lang["name"]) * 7 + 18
    if repo["stargazerCount"]:
        parts.append(f'<path transform="translate({x},{y - 12})" fill="{GOLD}" d="{STAR}"/>')
        parts.append(f'<text x="{x + 21}" y="{y}" class="s">{repo["stargazerCount"]}</text>')
    return frame(400, 140, repo["name"], "\n".join(parts))


def stats_card(user, repos):
    rows = [
        ("Total stars", sum(r["stargazerCount"] for r in repos)),
        ("Commits (last year)", user["contributionsCollection"]["totalCommitContributions"]),
        ("Pull requests", user["pullRequests"]["totalCount"]),
        ("Issues", user["issues"]["totalCount"]),
        ("Public projects", len(repos)),
    ]
    parts = ['<text x="25" y="35" class="h">GitHub Stats</text>']
    for i, (label, value) in enumerate(rows):
        y = 64 + i * 23
        parts.append(f'<circle cx="30" cy="{y - 5}" r="4" fill="{GOLD}"/>')
        parts.append(f'<text x="44" y="{y}" class="t">{label}</text>')
        parts.append(f'<text x="315" y="{y}" class="v" text-anchor="end">{value:,}</text>')
    return frame(340, 175, "GitHub Stats", "\n".join(parts))


def langs_card(repos, count=8):
    sizes, colors = {}, {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
            colors[name] = edge["node"]["color"] or FALLBACK
    top = sorted(sizes.items(), key=lambda item: -item[1])[:count]
    total = sum(size for _, size in top) or 1
    parts = [
        '<text x="25" y="35" class="h">Most Used Languages</text>',
        '<clipPath id="bar"><rect x="25" y="50" width="290" height="8" rx="4"/></clipPath>',
        '<g clip-path="url(#bar)">',
    ]
    x = 25.0
    for name, size in top:
        width = 290 * size / total
        parts.append(f'<rect x="{x:.2f}" y="50" width="{width:.2f}" height="8" fill="{colors[name]}"/>')
        x += width
    parts.append("</g>")
    for i, (name, size) in enumerate(top):
        cx, y = 30 + (i // 4) * 150, 84 + (i % 4) * 23
        parts.append(f'<circle cx="{cx}" cy="{y - 4}" r="5" fill="{colors[name]}"/>')
        parts.append(f'<text x="{cx + 11}" y="{y}" class="s">{escape(name)} {100 * size / total:.2f}%</text>')
    return frame(340, 175, "Most Used Languages", "\n".join(parts))


def main():
    login, out = sys.argv[1], Path(sys.argv[2])
    user, repos = fetch(login)
    by_name = {repo["name"]: repo for repo in repos}
    missing = [name for name in FEATURED if name not in by_name]
    if missing:
        sys.exit(f"Not found among public repos: {', '.join(missing)}")
    cards = {f"card-{name}.svg": repo_card(by_name[name]) for name in FEATURED}
    cards["card-stats.svg"] = stats_card(user, repos)
    cards["card-langs.svg"] = langs_card(repos)
    out.mkdir(parents=True, exist_ok=True)
    for filename, svg in cards.items():
        (out / filename).write_text(svg, encoding="utf-8")
    print(f"Wrote {len(cards)} cards to {out}")


if __name__ == "__main__":
    main()
