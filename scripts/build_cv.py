#!/usr/bin/env python3
"""Generate the interactive web CV from its long-form LaTeX source."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import unescape
from html.parser import HTMLParser
from itertools import combinations
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "_includes" / "cv-long.html"
PDF_OUTPUT = ROOT / "assets" / "AHWright_CV.pdf"
THEMES_OUTPUT = ROOT / "assets" / "cv" / "publication-themes.svg"
NETWORK_OUTPUT = ROOT / "assets" / "cv" / "collaboration-network.json"
OPENALEX_AUTHOR_ID = "A5021278661"
OPENALEX_AUTHOR_URL = f"https://openalex.org/{OPENALEX_AUTHOR_ID}"
OPENALEX_API = "https://api.openalex.org"
OPENALEX_USER_AGENT = (
    "AngusWright.github.io collaboration map (mailto:awright@astro.rub.de)"
)

CONDITIONS = {
    r"\ifx\short\false": True,
    r"\ifx\pubs\true": True,
    r"\ifx\true\false": False,
    r"\ifx\false\false": True,
}


def select_enabled_content(source: str) -> str:
    source = source[
        source.index(r"\begin{document}") + len(r"\begin{document}") :
        source.rindex(r"\end{document}")
    ]
    output: list[str] = []
    stack: list[tuple[bool, bool]] = []
    active = True

    for line in source.splitlines():
        stripped = line.strip()
        if stripped in CONDITIONS:
            condition = CONDITIONS[stripped]
            stack.append((active, condition))
            active = active and condition
            continue
        if stripped == r"\else":
            parent, condition = stack[-1]
            stack[-1] = (parent, not condition)
            active = parent and not condition
            continue
        if stripped.startswith(r"\fi"):
            parent, _ = stack.pop()
            active = parent
            continue
        if active and not stripped.startswith("%"):
            output.append(line)

    if stack:
        raise ValueError("Unclosed conditional in the CV source")
    return "\n".join(output)


def normalise_latex(source: str) -> str:
    source = source.replace(r"\input{publication-themes.tex}", "")
    source = re.sub(
        r"\\begin\{figure\}.*?\\end\{figure\}", "", source, flags=re.DOTALL
    )
    source = re.sub(
        r"\\begin\{(?:outerlist|innerlist)\}(?:\[[^]]*\])?",
        r"\\begin{itemize}",
        source,
    )
    source = re.sub(
        r"\\end\{(?:outerlist|innerlist)\}", r"\\end{itemize}", source
    )
    source = source.replace(r"\begin{etaremune}", r"\begin{enumerate}")
    source = source.replace(r"\end{etaremune}", r"\end{enumerate}")
    source = re.sub(r"\\begin\{minipage\}\{[^}]+\}", "", source)
    source = source.replace(r"\end{minipage}", "")
    source = re.sub(r"\\item\[[^]]*\]", r"\\item", source)
    source = re.sub(r"\\(?:blankline|newpage|newline)\b", "\n", source)
    source = re.sub(r"\\vspace\*?\{[^}]*\}", "", source)
    source = re.sub(r"\\setlength\{[^}]+\}\{[^}]+\}", "", source)
    source = re.sub(
        r"^\\makeheading.*$",
        lambda _: r"\section*{Curriculum Vitae}",
        source,
        flags=re.MULTILINE,
    )

    subsection_patterns = (
        r"^\{\\bf\s+([^}]+)\}%?\s*\n\s*\\hfill\s*\\textbf\{([^}]+)\}",
        r"^\\textbf\{([^}]+)\}\s*\n\s*\\hfill\s*\\textbf\{([^}]+)\}",
        r"^\{([^{}\\]+)\}%?\s*\n\s*\\hfill\s*\\textbf\{([^}]+)\}",
    )
    for pattern in subsection_patterns:
        source = re.sub(
            pattern,
            lambda match: rf"\subsection{{{match.group(1)} — {match.group(2)}}}",
            source,
            flags=re.MULTILINE,
        )
    return source


def convert_with_pandoc(source: str) -> str:
    result = subprocess.run(
        ["pandoc", "--from=latex", "--to=html5", "--mathml"],
        input=source,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(f"Pandoc could not convert the CV:\n{result.stderr.strip()}")
    return result.stdout


def section_slug(identifier: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", identifier.lower()).strip("-")


def navigation_title(title: str) -> str:
    return re.sub(
        r"\s+[—–-]\s+\d{4}\s+to\s+(?:present|\d{4})\s*$",
        "",
        title,
        flags=re.IGNORECASE,
    )


def make_interactive_subsections(
    content: str, section_identifier: str
) -> tuple[str, list[tuple[str, str]]]:
    heading_pattern = re.compile(
        r'<h2(?: class="[^"]*")? id="([^"]+)">(.*?)</h2>',
        flags=re.DOTALL,
    )
    matches = list(heading_pattern.finditer(content))
    if not matches:
        return content, []

    preamble = content[: matches[0].start()].strip()
    subsections: list[str] = []
    navigation: list[tuple[str, str]] = []
    for index, match in enumerate(matches):
        identifier = (
            f"{section_identifier}--{section_slug(match.group(1))}"
        )
        title_html = match.group(2).strip()
        title_text = " ".join(
            re.sub(r"<[^>]+>", "", unescape(title_html)).split()
        )
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        subsection_content = content[start:end].strip()
        item_count = len(re.findall(r"<li\b", subsection_content))
        count_label = (
            f'<span class="cv-subsection__count">{item_count} entries</span>'
            if item_count
            else '<span class="cv-subsection__count"> </span>'
        )
        subsections.append(
            f"""<section class="cv-subsection" id="{identifier}" data-cv-subsection>
  <details>
    <summary>
      <span class="cv-subsection__title">{title_html}</span>
      {count_label}
    </summary>
    <div class="cv-subsection__content" data-cv-subsection-content>
      {subsection_content}
    </div>
  </details>
</section>"""
        )
        navigation.append((identifier, navigation_title(title_text)))

    preamble_html = (
        f'<div class="cv-section__preamble">{preamble}</div>' if preamble else ""
    )
    return (
        f'{preamble_html}<div class="cv-subsections">{"".join(subsections)}</div>',
        navigation,
    )


def make_interactive_sections(html: str) -> str:
    html = re.sub(
        r'<h1 class="unnumbered"[^>]*>.*?</h1>',
        "",
        html,
        count=1,
        flags=re.DOTALL,
    )
    html = re.sub(
        r'<h1 id="contact-details">.*?</h1>.*?(?=<h1\b)',
        "",
        html,
        count=1,
        flags=re.DOTALL,
    )
    html = html.replace(
        "https://scixplorer.org/abs/2026A&amp;A",
        "https://scixplorer.org/abs/2026A%26A",
    )
    html = html.replace("<li>", '<li data-cv-item>')

    heading_pattern = re.compile(
        r'<h1(?: class="[^"]*")? id="([^"]+)">(.*?)</h1>',
        flags=re.DOTALL,
    )
    matches = list(heading_pattern.finditer(html))
    sections: list[str] = []
    navigation_groups: list[str] = []

    for index, match in enumerate(matches):
        identifier = section_slug(match.group(1))
        title_html = match.group(2).strip()
        title_text = " ".join(
            re.sub(r"<[^>]+>", "", unescape(title_html)).split()
        )
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(html)
        content = html[start:end].strip()
        item_count = len(re.findall(r"<li\b", content))
        content, subsection_navigation = make_interactive_subsections(
            content, identifier
        )
        count_label = (
            f'<span class="cv-section__count">{item_count} entries</span>'
            if item_count
            else '<span class="cv-section__count"> </span>'
        )
        open_attribute = " open" if index < 3 else ""
        sections.append(
            f"""<section class="cv-section" id="{identifier}" data-cv-section>
  <details{open_attribute}>
    <summary>
      <span class="cv-section__title">{title_html}</span>
      {count_label}
    </summary>
    <div class="cv-section__content" data-cv-section-content>
      {content}
    </div>
  </details>
</section>"""
        )
        subsection_links = "\n".join(
            f'<a href="#{subsection_identifier}" data-cv-subsection-link>'
            f"{subsection_title}</a>"
            for subsection_identifier, subsection_title in subsection_navigation
        )
        subsection_navigation_html = (
            f'<div class="cv-toc__subsections">{subsection_links}</div>'
            if subsection_links
            else ""
        )
        expanded_attribute = ' aria-expanded="false"' if subsection_links else ""
        navigation_groups.append(
            f"""<div class="cv-toc__group" data-cv-toc-group="{identifier}">
  <a class="cv-toc__section" href="#{identifier}"{expanded_attribute}>{title_text}</a>
  {subsection_navigation_html}
</div>"""
        )

    navigation = "\n".join(navigation_groups)
    return f"""<!-- Generated by scripts/build_cv.py; edit the LaTeX source, not this file. -->
<nav class="cv-toc" aria-label="CV sections" data-cv-toc>
  {navigation}
</nav>
<div class="cv-sections">
  {''.join(sections)}
</div>
"""


class PublicationTitleParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._active = False
        self._parts: list[str] = []
        self.titles: list[str] = []

    def handle_starttag(
        self, tag: str, attributes: list[tuple[str, str | None]]
    ) -> None:
        href = dict(attributes).get("href", "")
        if tag == "a" and href and href.startswith("https://scixplorer.org/abs/"):
            self._active = True
            self._parts = []

    def handle_data(self, data: str) -> None:
        if self._active:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._active:
            self.titles.append(" ".join("".join(self._parts).split()).strip("“”\"'"))
            self._active = False


def normalise_title(title: str) -> str:
    replacements = {"Λ": "lambda", "λ": "lambda", "×": "x", "⋆": "star"}
    for original, replacement in replacements.items():
        title = title.replace(original, replacement)
    title = unicodedata.normalize("NFKD", title)
    title = title.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "", title)


def openalex_request(path: str, parameters: dict[str, str | int]) -> dict:
    parameters = {**parameters, "mailto": "awright@astro.rub.de"}
    request = Request(
        f"{OPENALEX_API}{path}?{urlencode(parameters)}",
        headers={"User-Agent": OPENALEX_USER_AGENT},
    )
    for attempt in range(5):
        try:
            with urlopen(request, timeout=120) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504}:
                raise RuntimeError(
                    f"OpenAlex request failed ({error.code}): {path}"
                ) from error
        except (URLError, TimeoutError) as error:
            if attempt == 4:
                raise RuntimeError(f"OpenAlex request failed: {path}") from error
        if attempt == 4:
            break
        time.sleep(2**attempt)
    raise RuntimeError(f"OpenAlex request failed after retries: {path}")


def fetch_openalex_works() -> list[dict]:
    works: list[dict] = []
    page = 1
    while True:
        data = openalex_request(
            "/works",
            {
                "filter": f"author.id:{OPENALEX_AUTHOR_ID}",
                "per-page": 200,
                "page": page,
                "select": "id,display_name,publication_year",
            },
        )
        works.extend(data["results"])
        if len(works) >= data["meta"]["count"]:
            return works
        page += 1


def fetch_full_openalex_works(works: list[dict]) -> list[dict]:
    def fetch(work: dict) -> dict:
        work_id = work["id"].rsplit("/", 1)[-1]
        return openalex_request(
            f"/works/{work_id}",
            {
                "select": "id,display_name,publication_year,authorships",
            },
        )

    print(
        f"Fetching complete authorships for {len(works)} CV-matched publications...",
        file=sys.stderr,
    )
    with ThreadPoolExecutor(max_workers=5) as executor:
        return list(executor.map(fetch, works))


def fetch_institutions(institution_ids: set[str]) -> dict[str, dict]:
    institutions: dict[str, dict] = {}
    identifiers = sorted(identifier.rsplit("/", 1)[-1] for identifier in institution_ids)
    for start in range(0, len(identifiers), 50):
        batch = identifiers[start : start + 50]
        data = openalex_request(
            "/institutions",
            {
                "filter": f"openalex_id:{'|'.join(batch)}",
                "per-page": 200,
                "select": "id,display_name,geo,country_code,type",
            },
        )
        institutions.update({institution["id"]: institution for institution in data["results"]})
    return institutions


def preferred_institution(authorship: dict) -> dict | None:
    priorities = {
        "facility": 0,
        "education": 1,
        "healthcare": 2,
        "government": 3,
        "nonprofit": 4,
        "company": 5,
        "archive": 6,
        "other": 7,
    }
    institutions = authorship.get("institutions", [])
    if not institutions:
        return None
    return min(
        institutions,
        key=lambda institution: priorities.get(institution.get("type"), 8),
    )


def publication_titles(html: str) -> dict[str, str]:
    parser = PublicationTitleParser()
    parser.feed(html)
    return {normalise_title(title): title for title in parser.titles if title}


def build_collaboration_network(html: str) -> dict:
    cv_titles = publication_titles(html)
    works = fetch_openalex_works()
    matched_work_summaries = [
        work for work in works if normalise_title(work["display_name"]) in cv_titles
    ]
    matched_works = fetch_full_openalex_works(matched_work_summaries)

    collaborators: dict[str, dict] = {}
    collaborator_ids: set[str] = set()
    affiliation_ids: set[str] = set()
    unresolved_author_names: set[str] = set()
    institution_ids: set[str] = set()
    for work in matched_works:
        year = work.get("publication_year")
        for authorship in work.get("authorships", []):
            author = authorship.get("author", {})
            author_id = author.get("id")
            affiliation_ids.update(
                institution["id"]
                for institution in authorship.get("institutions", [])
                if institution.get("id")
            )
            if not author_id or author_id == OPENALEX_AUTHOR_URL:
                unresolved_name = (
                    author.get("display_name") or authorship.get("raw_author_name")
                )
                if not author_id and unresolved_name:
                    unresolved_author_names.add(unresolved_name.casefold().strip())
                continue
            collaborator_ids.add(author_id)
            institution = preferred_institution(authorship)
            if institution is None or not institution.get("id"):
                continue

            institution_id = institution["id"]
            institution_ids.add(institution_id)
            collaborator = collaborators.setdefault(
                author_id,
                {
                    "id": author_id,
                    "name": author.get("display_name") or authorship.get("raw_author_name"),
                    "works": set(),
                    "years": set(),
                    "institution_counts": Counter(),
                    "institution_latest_year": {},
                },
            )
            collaborator["works"].add(work["id"])
            if year:
                collaborator["years"].add(year)
                collaborator["institution_latest_year"][institution_id] = max(
                    year,
                    collaborator["institution_latest_year"].get(institution_id, year),
                )
            collaborator["institution_counts"][institution_id] += 1

    institution_data = fetch_institutions(institution_ids)
    locations: dict[str, dict] = {}
    collaborator_locations: dict[str, str] = {}
    omitted_without_geo = 0
    for collaborator in collaborators.values():
        primary_institution_id = max(
            collaborator["institution_counts"],
            key=lambda institution_id: (
                collaborator["institution_counts"][institution_id],
                collaborator["institution_latest_year"].get(institution_id, 0),
            ),
        )
        institution = institution_data.get(primary_institution_id)
        geo = institution.get("geo", {}) if institution else {}
        if geo.get("latitude") is None or geo.get("longitude") is None:
            omitted_without_geo += 1
            continue
        collaborator_locations[collaborator["id"]] = primary_institution_id

        location = locations.setdefault(
            primary_institution_id,
            {
                "institution_id": primary_institution_id,
                "institution": institution["display_name"],
                "city": geo.get("city"),
                "region": geo.get("region"),
                "country": geo.get("country"),
                "country_code": geo.get("country_code"),
                "latitude": geo["latitude"],
                "longitude": geo["longitude"],
                "work_ids": set(),
                "collaborators": [],
            },
        )
        shared_works = collaborator["works"]
        years = sorted(collaborator["years"])
        location["work_ids"].update(shared_works)
        location["collaborators"].append(
            {
                "id": collaborator["id"],
                "name": collaborator["name"],
                "shared_publications": len(shared_works),
                "first_year": years[0] if years else None,
                "last_year": years[-1] if years else None,
            }
        )

    serialised_locations = []
    for location in locations.values():
        location["collaborators"].sort(
            key=lambda collaborator: (
                -collaborator["shared_publications"],
                collaborator["name"],
            )
        )
        serialised_locations.append(
            {
                **{key: value for key, value in location.items() if key != "work_ids"},
                "collaborator_count": len(location["collaborators"]),
                "shared_publications": len(location["work_ids"]),
            }
        )
    serialised_locations.sort(
        key=lambda location: (-location["collaborator_count"], location["institution"])
    )
    location_indexes = {
        location["institution_id"]: index
        for index, location in enumerate(serialised_locations)
    }
    connection_works: dict[tuple[int, int], set[str]] = defaultdict(set)
    connection_years: dict[tuple[int, int], Counter] = defaultdict(Counter)
    for work in matched_works:
        work_locations = sorted(
            {
                location_indexes[collaborator_locations[author_id]]
                for authorship in work.get("authorships", [])
                if (author_id := authorship.get("author", {}).get("id"))
                in collaborator_locations
            }
        )
        for source_index, target_index in combinations(work_locations, 2):
            connection = (source_index, target_index)
            connection_works[connection].add(work["id"])
            if work.get("publication_year"):
                connection_years[connection][work["publication_year"]] += 1

    connections = [
        {
            "source": source_index,
            "target": target_index,
            "shared_publications": len(work_ids),
            "year_counts": sorted(connection_years[(source_index, target_index)].items()),
        }
        for (source_index, target_index), work_ids in connection_works.items()
    ]
    connections.sort(
        key=lambda connection: (
            -connection["shared_publications"],
            connection["source"],
            connection["target"],
        )
    )
    years = [
        work["publication_year"] for work in matched_works if work.get("publication_year")
    ]

    return {
        "metadata": {
            "generated_on": date.today().isoformat(),
            "source": "OpenAlex publication authorships and institution geographies",
            "openalex_author_id": OPENALEX_AUTHOR_ID,
            "cv_publications": len(cv_titles),
            "matched_publications": len(matched_works),
            "openalex_publications": len(works),
            "collaborators": len(collaborator_ids),
            "collaborators_with_affiliation": len(collaborators),
            "unresolved_author_names": len(unresolved_author_names),
            "affiliations": len(affiliation_ids),
            "mapped_collaborators": sum(
                location["collaborator_count"] for location in serialised_locations
            ),
            "mapped_institutions": len(serialised_locations),
            "collaboration_links": len(connections),
            "omitted_without_affiliation": len(collaborator_ids) - len(collaborators),
            "omitted_without_geography": omitted_without_geo,
            "first_year": min(years) if years else None,
            "last_year": max(years) if years else None,
        },
        "home": {
            "institution": "Ruhr University Bochum",
            "city": "Bochum",
            "country": "Germany",
            "latitude": 51.48165,
            "longitude": 7.21648,
        },
        "locations": serialised_locations,
        "connections": connections,
    }


def write_collaboration_network(html: str) -> None:
    network = build_collaboration_network(html)
    NETWORK_OUTPUT.write_text(
        json.dumps(network, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        + "\n",
        encoding="utf-8",
    )


def copy_assets(source: Path) -> None:
    pdf_source = source.with_suffix(".pdf")
    themes_source = source.parent / "publication-themes.svg"
    if not pdf_source.exists():
        raise FileNotFoundError(f"CV PDF not found: {pdf_source}")
    if not themes_source.exists():
        raise FileNotFoundError(f"Publication themes graphic not found: {themes_source}")

    THEMES_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pdf_source, PDF_OUTPUT)
    shutil.copy2(themes_source, THEMES_OUTPUT)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build the interactive HTML CV from the long-form LaTeX CV."
    )
    parser.add_argument("source", type=Path, help="Path to the CV .tex source")
    parser.add_argument(
        "--skip-network",
        action="store_true",
        help="regenerate the CV without refreshing the OpenAlex collaboration map",
    )
    arguments = parser.parse_args()
    source = arguments.source.expanduser().resolve()
    if not source.exists():
        parser.error(f"CV source does not exist: {source}")

    latex = normalise_latex(select_enabled_content(source.read_text(encoding="utf-8")))
    html = make_interactive_sections(convert_with_pandoc(latex))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(html, encoding="utf-8")
    copy_assets(source)
    if not arguments.skip_network:
        write_collaboration_network(html)
    print(f"Generated {OUTPUT.relative_to(ROOT)} from {source}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)
