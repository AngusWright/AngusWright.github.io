# AngusWright.github.io

Personal academic website for Dr Angus H. Wright, built with Jekyll and deployed through GitHub Pages.

## Editing the website

Page content lives in the Markdown files at the repository root, including [`index.md`](index.md),
[`publications.md`](publications.md), [`lectures.md`](lectures.md), [`astroinformatics.md`](astroinformatics.md),
[`CV.md`](CV.md), and [`links.md`](links.md).
Site-wide details and navigation links live in [`_config.yml`](_config.yml).

The visual presentation is separated into:

- [`_layouts/default.html`](_layouts/default.html) for the page structure;
- [`assets/css/site.css`](assets/css/site.css) for colours, typography, and responsive layout; and
- [`assets/js/site.js`](assets/js/site.js) for the light/dark theme control.

## Local preview

Install Ruby 3.3.10 (or a compatible current Ruby), then run:

```sh
gem install bundler
./scripts/serve
```

Open <http://127.0.0.1:4000/>. Jekyll automatically rebuilds the site when a source file changes, and LiveReload
refreshes the browser.

To test the production build without starting a server:

```sh
bundle exec jekyll build
```

The generated site is written to `_site/`, which is ignored by Git.

## Updating the long-form CV

The interactive CV is generated from the LaTeX source, so the website does not require the CV to be maintained twice.
Activate the `ruby` mamba environment, then run:

```sh
python scripts/build_cv.py ~/Documents/CV/2026c/AHWright_CV_short.tex
```

This regenerates `_includes/cv-long.html`, copies the matching PDF to `assets/AHWright_CV.pdf`, and updates the
publication-themes graphic. It also refreshes `assets/cv/collaboration-network.json` from OpenAlex, matching OpenAlex
works to the publication titles in the CV, fetching each matched work's complete author list, and resolving coauthor
locations from their publication-time affiliations. Institution-to-institution links are generated from coauthors who
appear together on those matched CV publications.
Use `--skip-network` for an offline CV-only update. The HTML intentionally uses the site's public contact details rather
than reproducing the date of birth and private telephone number from the PDF.
