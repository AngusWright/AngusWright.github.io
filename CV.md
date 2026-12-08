---
layout: default
title: Curriculum Vitae
description: Interactive long-form academic curriculum vitae for Dr Angus H. Wright.
---

<div class="cv-intro">
  <p>
    This interactive CV contains my long-form academic record, including research interests, education, employment,
    grants, leadership, teaching, supervision, software, presentations, and publications.
  </p>
  <div class="cv-actions">
    <a class="button button--primary" href="{{ '/assets/AHWright_CV.pdf' | relative_url }}">Download PDF</a>
    <button class="button button--secondary" type="button" data-cv-print>Print this page</button>
  </div>
</div>

<figure class="cv-themes">
  <img
    src="{{ '/assets/cv/publication-themes.svg' | relative_url }}"
    alt="Diagram showing the overlapping scientific themes represented in Angus Wright's publications"
    loading="lazy"
  >
  <figcaption>Research themes represented across my publication record.</figcaption>
</figure>

<div class="cv-tools" role="search">
  <label for="cv-search">Search the CV</label>
  <div class="cv-tools__row">
    <input
      id="cv-search"
      type="search"
      placeholder="Try “weak lensing”, “Euclid”, or “2025”"
      autocomplete="off"
      data-cv-search
    >
    <button class="button button--secondary" type="button" data-cv-expand>Expand all</button>
    <button class="button button--secondary" type="button" data-cv-collapse>Collapse all</button>
  </div>
  <p class="cv-search-status" aria-live="polite" data-cv-status></p>
</div>

<div class="cv-browser" data-cv-browser>
  {% include cv-long.html %}
</div>
