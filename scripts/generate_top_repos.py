"""Generate a Tokyo Night SVG card showing top contributed public GitHub repos."""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "RavishkaB2003")
LIMIT = int(os.environ.get("TOP_REPOS_LIMIT", "5"))
OUTPUT_PATH = Path(os.environ.get("OUTPUT_PATH", "assets/top-repos.svg"))

# Tokyo Night palette matched to github-readme-stats (theme=tokyonight)
BG = "#1a1b27"
BORDER = "#2f3549"
TITLE = "#70a5fd"
TEXT = "#e4e2e2"
MUTED = "#a9b1d6"
ACCENT_PURPLE = "#bf91f3"
ACCENT_TEAL = "#38bdae"
TRACK = "#242938"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      commitContributionsByRepository(maxRepositories: 25) {
        contributions {
          totalCount
        }
        repository {
          name
          nameWithOwner
          isPrivate
          url
          primaryLanguage {
            name
            color
          }
        }
      }
    }
  }
}
"""


def fetch_contributions(token: str, username: str) -> tuple[int, list[dict]]:
    payload = json.dumps(
        {"query": GRAPHQL_QUERY, "variables": {"login": username}}
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "top-repos-svg-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL returned errors: {data['errors']}")

    collection = (
        data.get("data", {})
        .get("user", {})
        .get("contributionsCollection")
    )
    if collection is None:
        raise RuntimeError("Missing contributionsCollection in GraphQL response")

    total_commits = int(collection.get("totalCommitContributions", 0))
    entries = []
    for item in collection.get("commitContributionsByRepository", []):
        repo = item.get("repository") or {}
        if repo.get("isPrivate"):
            continue
        count = int((item.get("contributions") or {}).get("totalCount", 0))
        if count <= 0:
            continue
        lang = repo.get("primaryLanguage") or {}
        entries.append(
            {
                "name": repo.get("nameWithOwner") or repo.get("name") or "unknown",
                "short_name": repo.get("name") or "unknown",
                "commits": count,
                "lang": lang.get("name") or "Other",
                "color": lang.get("color") or ACCENT_PURPLE,
            }
        )

    entries.sort(key=lambda r: (-r["commits"], r["name"].lower()))
    return total_commits, entries[:LIMIT]


def truncate(text: str, max_len: int) -> str:
    return text if len(text) <= max_len else text[: max_len - 1] + "…"


def render_svg(username: str, total_commits: int, repos: list[dict]) -> str:
    width = 820
    pad_x = 28
    header_h = 62
    row_h = 46
    footer_h = 34
    rows = max(len(repos), 1)
    height = header_h + rows * row_h + footer_h

    max_commits = max((r["commits"] for r in repos), default=1)
    bar_x = 390
    bar_w = 320
    updated_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    parts = [
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'fill="none" xmlns="http://www.w3.org/2000/svg" role="img" '
        f'aria-label="Top Contributed Repositories for {html.escape(username)}">',
        "<style>",
        "  .title { font: 700 18px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; }",
        "  .subtitle { font: 400 12px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; }",
        "  .repo { font: 600 13.5px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; }",
        "  .meta { font: 500 12px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; }",
        "  .count { font: 600 12.5px 'Segoe UI', Ubuntu, -apple-system, BlinkMacSystemFont, sans-serif; }",
        "</style>",
        "<defs>",
        '  <linearGradient id="barGrad" x1="0%" y1="0%" x2="100%" y2="0%">',
        f'    <stop offset="0%" stop-color="{TITLE}" />',
        f'    <stop offset="100%" stop-color="{ACCENT_TEAL}" />',
        "  </linearGradient>",
        "</defs>",
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" fill="{BG}" stroke="{BORDER}" />',
        f'<text x="{pad_x}" y="34" class="title" fill="{TITLE}">Top Contributed Repositories</text>',
        f'<text x="{width - pad_x}" y="34" text-anchor="end" class="subtitle" fill="{MUTED}">'
        f"{total_commits:,} commits in the last year</text>",
        f'<line x1="{pad_x}" y1="48" x2="{width - pad_x}" y2="48" stroke="{BORDER}" stroke-width="1" />',
    ]

    if not repos:
        parts.append(
            f'<text x="{width / 2:.1f}" y="{header_h + 26}" text-anchor="middle" '
            f'class="meta" fill="{MUTED}">No public repository commit contributions found.</text>'
        )
    else:
        for idx, repo in enumerate(repos):
            y_top = header_h + idx * row_h
            y_mid = y_top + 20
            display_name = repo["short_name"] if repo["name"].startswith(f"{username}/") else repo["name"]
            display_name = html.escape(truncate(display_name, 34))
            lang_name = html.escape(repo["lang"])
            lang_color = html.escape(repo["color"])
            commits = repo["commits"]
            fill_w = max(8.0, (commits / max_commits) * bar_w)
            label = "commit" if commits == 1 else "commits"

            parts.extend(
                [
                    f'<text x="{pad_x}" y="{y_mid}" class="repo" fill="{TEXT}">{display_name}</text>',
                    f'<circle cx="{pad_x + 5}" cy="{y_mid + 16}" r="4.5" fill="{lang_color}" />',
                    f'<text x="{pad_x + 15}" y="{y_mid + 20}" class="meta" fill="{MUTED}">{lang_name}</text>',
                    f'<rect x="{bar_x}" y="{y_mid - 7}" width="{bar_w}" height="10" rx="5" fill="{TRACK}" />',
                    f'<rect x="{bar_x}" y="{y_mid - 7}" width="{fill_w:.1f}" height="10" rx="5" fill="url(#barGrad)" />',
                    f'<text x="{width - pad_x}" y="{y_mid + 2}" text-anchor="end" class="count" fill="{ACCENT_TEAL}">'
                    f"{commits} {label}</text>",
                ]
            )

    footer_y = height - 12
    parts.extend(
        [
            f'<text x="{pad_x}" y="{footer_y}" class="subtitle" fill="{MUTED}">'
            f'Auto-generated via GitHub Actions · @{html.escape(username)}</text>',
            f'<text x="{width - pad_x}" y="{footer_y}" text-anchor="end" class="subtitle" fill="{MUTED}">'
            f"Updated {html.escape(updated_utc)}</text>",
            "</svg>",
        ]
    )
    return "\n".join(parts) + "\n"


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        print("Error: GITHUB_TOKEN or GH_TOKEN must be set.", file=sys.stderr)
        return 1

    try:
        total_commits, repos = fetch_contributions(token, USERNAME)
    except (urllib.error.URLError, RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error fetching contributions: {exc}", file=sys.stderr)
        return 1

    svg = render_svg(USERNAME, total_commits, repos)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = OUTPUT_PATH.with_suffix(".svg.tmp")
    tmp_path.write_text(svg, encoding="utf-8")
    tmp_path.replace(OUTPUT_PATH)
    print(f"Generated {OUTPUT_PATH} ({len(repos)} repos, {total_commits} total commits).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
