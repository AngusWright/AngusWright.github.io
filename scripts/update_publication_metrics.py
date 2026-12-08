#!/usr/bin/env python3
"""Update the publication metrics section in publications.md from ADS/SciX."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent.parent
PUBLICATIONS = ROOT / "publications.md"
ORCID = "0000-0001-7363-7932"
LIBRARY_URL = "https://ui.adsabs.harvard.edu/user/libraries/atjyraxzSK2XrjBBD_RgTQ"
REPORT_URL = f"https://scixplorer.org/search/metrics?q=orcid%3A{ORCID}"
READER_URL = f"https://r.jina.ai/{REPORT_URL}"
START_MARKER = "<!-- publication-metrics:start -->"
END_MARKER = "<!-- publication-metrics:end -->"
NUMBER_PATTERN = re.compile(r"^\d+(?:\.\d+)?$")


def fetch_report() -> str:
    request = Request(
        READER_URL,
        headers={
            "User-Agent": "AngusWright.github.io publication metrics updater",
            "X-No-Cache": "true",
        },
    )
    try:
        with urlopen(request, timeout=60) as response:
            return response.read().decode("utf-8")
    except (HTTPError, URLError, TimeoutError) as error:
        raise RuntimeError(f"Could not retrieve the ADS/SciX metrics report: {error}") from error


def extract_metric(report: str, label: str) -> tuple[str, str]:
    row_pattern = re.compile(
        rf"^\|\s*{re.escape(label)}\s*\|\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|$",
        re.MULTILINE,
    )
    match = row_pattern.search(report)
    if match is None:
        raise ValueError(f"Metric not found in ADS/SciX report: {label}")

    values = tuple(value.strip() for value in match.groups())
    if not all(NUMBER_PATTERN.fullmatch(value) for value in values):
        raise ValueError(f"Unexpected value for {label}: {values}")
    return values


def display_number(value: str) -> str:
    return f"{int(value):,}" if value.isdigit() else value


def render_section(report: str) -> str:
    papers = extract_metric(report, "Number of papers")
    citations = extract_metric(report, "Total citations")
    average_citations = extract_metric(report, "Average citations")
    median_citations = extract_metric(report, "Median citations")
    self_citations, _ = extract_metric(report, "Number of self-citations")
    h_index = extract_metric(report, "h-index")
    i10_index = extract_metric(report, "i10-index")
    today = date.today()
    updated = f"{today.day} {today.strftime('%B %Y')}"

    rows = (
        ("Publications", papers),
        ("Total citations", citations),
        ("Average citations per publication", average_citations),
        ("Median citations per publication", median_citations),
        ("h-index", h_index),
        ("i10-index", i10_index),
    )
    table_rows = "\n".join(
        f"""\
    <tr>
      <th scope="row">{label}</th>
      <td align="right">{display_number(total)}</td>
      <td align="right">{display_number(refereed)}</td>
    </tr>"""
        for label, (total, refereed) in rows
    )

    return f"""\
{START_MARKER}
## Publication & Citation Metrics

According to [NASA ADS/SciX]({LIBRARY_URL}), as of {updated}:

<table>
  <thead>
    <tr>
      <th scope="col">Metric</th>
      <th scope="col" align="right">All publications</th>
      <th scope="col" align="right">Refereed publications</th>
    </tr>
  </thead>
  <tbody>
{table_rows}
  </tbody>
</table>

These citation counts include {display_number(self_citations)} self-citations. See the
[full ADS/SciX metrics report]({REPORT_URL})
for additional normalized citation, readership, and download statistics.
{END_MARKER}"""


def fetch_section(attempts: int = 3) -> str:
    for attempt in range(1, attempts + 1):
        try:
            return render_section(fetch_report())
        except (RuntimeError, ValueError):
            if attempt == attempts:
                raise
            time.sleep(5 * attempt)
    raise RuntimeError("Could not retrieve a complete ADS/SciX metrics report")


def update_publications(section: str) -> bool:
    publications = PUBLICATIONS.read_text(encoding="utf-8")
    block_pattern = re.compile(
        rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}",
        re.DOTALL,
    )
    updated, replacements = block_pattern.subn(section, publications)
    if replacements != 1:
        raise RuntimeError(
            f"Expected one metrics block in {PUBLICATIONS}, found {replacements}"
        )
    if updated == publications:
        return False

    PUBLICATIONS.write_text(updated, encoding="utf-8")
    return True


def run_git(*arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=ROOT, check=True)


def publications_are_dirty() -> bool:
    result = subprocess.run(
        ["git", "status", "--porcelain", "--", PUBLICATIONS.name],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return bool(result.stdout.strip())


def publish_update() -> None:
    run_git("add", "--", PUBLICATIONS.name)
    result = subprocess.run(
        ["git", "diff", "--cached", "--quiet", "--", PUBLICATIONS.name],
        cwd=ROOT,
        check=False,
    )
    if result.returncode == 0:
        return
    if result.returncode != 1:
        raise RuntimeError("Could not inspect the staged publication metrics update")

    run_git(
        "commit",
        "-m",
        "Update publication metrics",
        "-m",
        "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>",
        "--",
        PUBLICATIONS.name,
    )
    run_git("push")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Refresh publication and citation metrics in publications.md."
    )
    parser.add_argument(
        "--publish",
        action="store_true",
        help="commit publications.md and push the update after refreshing it",
    )
    arguments = parser.parse_args()

    if arguments.publish:
        if publications_are_dirty():
            raise RuntimeError(
                f"Refusing to publish because {PUBLICATIONS.name} already has local changes"
            )

    changed = update_publications(fetch_section())
    if not changed:
        print("Publication metrics are already current.")
        return 0

    print(f"Updated {PUBLICATIONS}.")
    if arguments.publish:
        publish_update()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)
