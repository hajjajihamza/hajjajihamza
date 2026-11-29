#!/usr/bin/env python3
"""Generate theme-aware profile cards and refresh public recent repository links."""

from __future__ import annotations

import html
import json
import os
import re
import sys
import tempfile
from collections import Counter
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
USER = "hajjajihamza"
API = "https://api.github.com"
README = ROOT / "README.md"


def get(url: str):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "hajjajihamza-profile-readme"}
    token = os.getenv("GITHUB_TOKEN")
    if token and url.startswith(API):
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, headers=headers)
    with urlopen(request, timeout=30) as response:
        return response.read()


def write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as output:
            output.write(content)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


class ContributionParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.weeks: dict[date, int] = {}
        self.day_ids: dict[str, date] = {}
        self.capture_date: date | None = None
        self.capture_text = False
        self.text = ""
        self.total: int | None = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "h2" and "js-contribution-activity-description" in attributes.get("id", ""):
            self.capture_text, self.capture_date, self.text = True, None, ""
        elif tag == "td" and "ContributionCalendar-day" in attributes.get("class", ""):
            try:
                self.day_ids[attributes["id"]] = date.fromisoformat(attributes["data-date"])
            except (KeyError, ValueError):
                pass
        elif tag == "tool-tip":
            self.capture_date = self.day_ids.get(attributes.get("for", ""))
            self.capture_text, self.text = True, ""

    def handle_data(self, data):
        if self.capture_text:
            self.text += data

    def handle_endtag(self, tag):
        if tag not in {"h2", "tool-tip"} or not self.capture_text:
            return
        clean = " ".join(self.text.split())
        if tag == "h2":
            match = re.search(r"([\d,]+)\s+contributions?\s+in the last year", clean, re.I)
            if match:
                self.total = int(match.group(1).replace(",", ""))
        elif self.capture_date:
            match = re.search(r"([\d,]+) contributions? on", clean, re.I)
            self.weeks[self.capture_date] = int(match.group(1).replace(",", "")) if match else 0
        self.capture_text, self.capture_date = False, None


def recent_repository_markdown(repositories: list[dict]) -> str:
    selected = [repo for repo in repositories if repo.get("name") != USER and not repo.get("fork")]
    selected.sort(key=lambda repo: repo.get("pushed_at") or "", reverse=True)
    lines = []
    for repo in selected[:5]:
        pushed = repo.get("pushed_at")
        date_label = datetime.fromisoformat(pushed.replace("Z", "+00:00")).strftime("%b %Y") if pushed else "date unavailable"
        description = repo.get("description") or repo.get("language") or "Public repository"
        lines.append(f"- [{repo['name']}]({repo['html_url']}) — {html.escape(description)} · updated {date_label}")
    if not lines:
        raise RuntimeError("GitHub returned no public repositories to show")
    return "\n".join(lines)


def svg_stats(profile: dict, repositories: list[dict], contributions: int, mode: str) -> str:
    dark = mode == "dark"
    background = "#221B17" if dark else "#FFF8F2"
    surface = "#352119" if dark else "#FFFFFF"
    foreground = "#FFF4EA" if dark else "#352119"
    muted = "#D2B7A5" if dark else "#7A6254"
    accent = "#F3A36F" if dark else "#B55529"
    own = [repo for repo in repositories if not repo.get("fork") and repo.get("name") != USER]
    stars = sum(repo.get("stargazers_count", 0) for repo in own)
    language_counts = Counter(repo.get("language") for repo in own if repo.get("language"))
    top_languages = " · ".join(name for name, _ in language_counts.most_common(4)) or "No language data"
    metrics = [
        (str(profile.get("public_repos", 0)), "PUBLIC REPOSITORIES"),
        (str(stars), "STARS ON OWN REPOSITORIES"),
        (str(profile.get("followers", 0)), "FOLLOWERS"),
        (str(contributions), "PROFILE CONTRIBUTIONS · 1 YEAR"),
    ]
    cards = []
    for index, (value, label) in enumerate(metrics):
        x = 16 + index * 220
        cards.append(
            f'<rect x="{x}" y="18" width="204" height="103" rx="14" fill="{surface}" stroke="{accent}" stroke-opacity=".24"/>'
            f'<text x="{x + 18}" y="65" fill="{foreground}" font-family="Arial, sans-serif" font-size="34" font-weight="700">{html.escape(value)}</text>'
            f'<text x="{x + 18}" y="94" fill="{muted}" font-family="Arial, sans-serif" font-size="10" letter-spacing=".6">{html.escape(label)}</text>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="169" viewBox="0 0 900 169" role="img" aria-labelledby="t d">'
        f'<title id="t">Public GitHub profile metrics</title><desc id="d">{html.escape(top_languages)} are the most common primary languages in owned public repositories.</desc>'
        f'<rect width="900" height="169" rx="18" fill="{background}"/>{"".join(cards)}'
        f'<text x="18" y="151" fill="{muted}" font-family="Arial, sans-serif" font-size="12">Most common repository languages: {html.escape(top_languages)}</text></svg>'
    )


def svg_contributions(weeks: dict[date, int], total: int, mode: str) -> str:
    dark = mode == "dark"
    background = "#221B17" if dark else "#FFF8F2"
    foreground = "#FFF4EA" if dark else "#352119"
    muted = "#D2B7A5" if dark else "#7A6254"
    levels = ["#46352C", "#7A452E", "#B55529", "#E27133", "#F3A36F"] if dark else ["#F3E9E1", "#F4C8A8", "#E99B6D", "#D86D35", "#9F431F"]
    today = date.today()
    current_sunday = today - timedelta(days=(today.weekday() + 1) % 7)
    first_sunday = current_sunday - timedelta(weeks=52)
    ordered_weeks = [first_sunday + timedelta(weeks=index) for index in range(53)]
    maximum = max((weeks.get(day, 0) for day in ordered_weeks), default=0)
    squares = []
    months = []
    last_month = None
    for col, week in enumerate(ordered_weeks):
        count = weeks.get(week, 0)
        level = 0 if count == 0 else min(4, 1 + int(count >= 2) + int(count >= 5) + int(count >= 10))
        x = 118 + col * 14
        bar_height = 8 + (round(32 * count / maximum) if maximum else 0)
        squares.append(f'<rect x="{x}" y="{104 - bar_height}" width="9" height="{bar_height}" rx="2" fill="{levels[level]}"><title>Week of {week.isoformat()}: {count} contributions</title></rect>')
        if week.month != last_month:
            months.append(f'<text x="{x}" y="42" fill="{muted}" font-family="Arial,sans-serif" font-size="10">{week.strftime("%b")}</text>')
            last_month = week.month
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="145" viewBox="0 0 900 145" role="img" aria-labelledby="t d">'
        f'<title id="t">GitHub profile contributions during the past year</title><desc id="d">{total} contributions shown on the public profile. Bars show weekly volume for the past year.</desc>'
        f'<rect width="900" height="145" rx="18" fill="{background}"/><text x="20" y="29" fill="{foreground}" font-family="Arial,sans-serif" font-size="15" font-weight="700">{total} contributions shown on the profile in the past year</text>'
        f'{"".join(months)}<path d="M118 104H845" stroke="{muted}" stroke-opacity=".22"/>{"".join(squares)}'
        f'<text x="20" y="130" fill="{muted}" font-family="Arial,sans-serif" font-size="10">Weekly activity · bars are scaled to the busiest week</text></svg>'
    )


def main() -> None:
    profile = json.loads(get(f"{API}/users/{USER}").decode("utf-8"))
    repositories = json.loads(get(f"{API}/users/{USER}/repos?per_page=100&type=owner&sort=updated").decode("utf-8"))
    if not isinstance(repositories, list) or not repositories:
        raise RuntimeError("GitHub repository response was empty or malformed")

    calendar_parser = ContributionParser()
    calendar_parser.feed(get(f"https://github.com/users/{USER}/contributions").decode("utf-8", "replace"))
    if not calendar_parser.weeks or calendar_parser.total is None:
        raise RuntimeError("Could not parse the public contribution calendar")

    recent_markdown = recent_repository_markdown(repositories)
    stats_dark = svg_stats(profile, repositories, calendar_parser.total, "dark")
    stats_light = svg_stats(profile, repositories, calendar_parser.total, "light")
    calendar_dark = svg_contributions(calendar_parser.weeks, calendar_parser.total, "dark")
    calendar_light = svg_contributions(calendar_parser.weeks, calendar_parser.total, "light")

    readme = README.read_text(encoding="utf-8")
    start, end = "<!-- RECENT_REPOSITORIES:START -->", "<!-- RECENT_REPOSITORIES:END -->"
    if readme.count(start) != 1 or readme.count(end) != 1:
        raise RuntimeError("README repository markers must each occur exactly once")
    before, remainder = readme.split(start, 1)
    _, after = remainder.split(end, 1)
    next_readme = f"{before}{start}\n{recent_markdown}\n{end}{after}"

    # Gather and validate every response before replacing any last-known-good asset.
    write_atomic(ROOT / "assets/stats/overview-dark.svg", stats_dark)
    write_atomic(ROOT / "assets/stats/overview-light.svg", stats_light)
    write_atomic(ROOT / "assets/contributions/calendar-dark.svg", calendar_dark)
    write_atomic(ROOT / "assets/contributions/calendar-light.svg", calendar_light)
    write_atomic(README, next_readme)
    print(f"Updated public profile cards and {len(repositories)} repository records.")


if __name__ == "__main__":
    try:
        main()
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, RuntimeError) as error:
        print(f"Profile refresh failed; existing generated files were left in place: {error}", file=sys.stderr)
        raise SystemExit(1)
