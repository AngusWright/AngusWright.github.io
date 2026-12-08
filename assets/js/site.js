const themeToggle = document.querySelector(".theme-toggle");

if (themeToggle) {
  const updateLabel = () => {
    const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    themeToggle.setAttribute("aria-label", `Switch to ${nextTheme} theme`);
  };

  updateLabel();

  themeToggle.addEventListener("click", () => {
    const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = nextTheme;
    localStorage.setItem("theme", nextTheme);
    updateLabel();
  });
}

const cvBrowser = document.querySelector("[data-cv-browser]");

if (cvBrowser) {
  const sections = [...cvBrowser.querySelectorAll("[data-cv-section]")];
  const tocGroups = [...cvBrowser.querySelectorAll("[data-cv-toc-group]")];
  const search = document.querySelector("[data-cv-search]");
  const status = document.querySelector("[data-cv-status]");

  const activateTocGroup = (identifier) => {
    tocGroups.forEach((group) => {
      const active = group.dataset.cvTocGroup === identifier;
      group.classList.toggle("is-active", active);
      group
        .querySelector(".cv-toc__section[aria-expanded]")
        ?.setAttribute("aria-expanded", String(active));
    });
  };

  const setAllSections = (open) => {
    sections.forEach((section) => {
      section.querySelectorAll("details").forEach((details) => {
        details.open = open;
      });
    });
  };

  document.querySelector("[data-cv-expand]")?.addEventListener("click", () => {
    setAllSections(true);
  });

  document.querySelector("[data-cv-collapse]")?.addEventListener("click", () => {
    setAllSections(false);
  });

  document.querySelector("[data-cv-print]")?.addEventListener("click", () => {
    setAllSections(true);
    window.print();
  });

  cvBrowser.querySelectorAll("[data-cv-toc] .cv-toc__section").forEach((link) => {
    link.addEventListener("click", () => {
      const section = document.querySelector(link.hash);
      if (section) {
        section.querySelector(":scope > details").open = true;
        activateTocGroup(section.id);
      }
    });
  });

  cvBrowser.querySelectorAll("[data-cv-subsection-link]").forEach((link) => {
    link.addEventListener("click", () => {
      const subsection = document.querySelector(link.hash);
      const group = link.closest("[data-cv-toc-group]");
      const section = document.getElementById(group.dataset.cvTocGroup);
      if (section && subsection) {
        section.hidden = false;
        subsection.hidden = false;
        section.querySelector(":scope > details").open = true;
        subsection.querySelector(":scope > details").open = true;
        activateTocGroup(section.id);
      }
    });
  });

  sections.forEach((section) => {
    const details = section.querySelector(":scope > details");
    details.addEventListener("toggle", () => {
      if (details.open) {
        activateTocGroup(section.id);
      }
    });
    details.querySelector(":scope > summary").addEventListener("click", () => {
      activateTocGroup(section.id);
    });
  });

  search?.addEventListener("input", () => {
    const query = search.value.trim().toLocaleLowerCase();
    let visibleItems = 0;
    let visibleSections = 0;

    sections.forEach((section) => {
      const details = section.querySelector("details");
      const title = section.querySelector(".cv-section__title").textContent.toLocaleLowerCase();
      const items = [...section.querySelectorAll("[data-cv-item]")];
      const subsections = [...section.querySelectorAll("[data-cv-subsection]")];
      const titleMatches = title.includes(query);
      let sectionMatches = titleMatches || !query;

      items.forEach((item) => {
        const matches = !query || titleMatches || item.textContent.toLocaleLowerCase().includes(query);
        item.hidden = !matches;
        if (matches) {
          visibleItems += 1;
          sectionMatches = true;
        }
      });

      subsections.forEach((subsection) => {
        const subsectionTitle = subsection
          .querySelector(".cv-subsection__title")
          .textContent.toLocaleLowerCase();
        const subsectionItems = [...subsection.querySelectorAll("[data-cv-item]")];
        const subsectionTitleMatches = subsectionTitle.includes(query);
        if (query && subsectionTitleMatches && !titleMatches) {
          subsectionItems.forEach((item) => {
            if (item.hidden) {
              item.hidden = false;
              visibleItems += 1;
            }
          });
        }
        const subsectionMatches =
          !query ||
          titleMatches ||
          subsectionTitleMatches ||
          subsectionItems.some((item) => !item.hidden);
        subsection.hidden = !subsectionMatches;
        if (subsectionMatches) {
          sectionMatches = true;
          if (query) {
            subsection.querySelector(":scope > details").open = true;
          }
        }
      });

      section.hidden = !sectionMatches;
      if (sectionMatches) {
        visibleSections += 1;
        if (query) {
          details.open = true;
        }
      }
    });

    status.textContent = query
      ? `${visibleItems.toLocaleString()} matching entries across ${visibleSections} sections`
      : "";
  });

  if (window.location.hash) {
    const target = document.querySelector(window.location.hash);
    const subsection = target?.closest("[data-cv-subsection]");
    const section = target?.closest("[data-cv-section]");
    if (section) {
      section.querySelector(":scope > details").open = true;
      if (subsection) {
        subsection.querySelector(":scope > details").open = true;
      }
      activateTocGroup(section.id);
    }
  }
}

const networkExplorer = document.querySelector("[data-network-map]");

if (networkExplorer) {
  const source = networkExplorer.dataset.networkSource;
  const summary = networkExplorer.querySelector("[data-network-summary]");
  const status = networkExplorer.querySelector("[data-network-status]");
  const results = networkExplorer.querySelector("[data-network-results]");
  const search = networkExplorer.querySelector("[data-network-search]");
  const minimum = networkExplorer.querySelector("[data-network-min]");
  const minimumValue = networkExplorer.querySelector("[data-network-min-value]");
  const yearSelect = networkExplorer.querySelector("[data-network-year]");
  const showLines = networkExplorer.querySelector("[data-network-lines]");

  const escapeHtml = (value) =>
    String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");

  const pluralise = (value, singular, plural = `${singular}s`) =>
    `${value.toLocaleString()} ${value === 1 ? singular : plural}`;

  const initialiseNetwork = async () => {
    if (!window.L) {
      throw new Error("The map library could not be loaded.");
    }

    const response = await fetch(source);
    if (!response.ok) {
      throw new Error(`The collaboration data could not be loaded (${response.status}).`);
    }
    const data = await response.json();
    const map = L.map("collaboration-map", {
      worldCopyJump: true,
      minZoom: 2,
    }).setView([35, 5], 2);

    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 18,
    }).addTo(map);

    [
      ["coauthor-lines", 390],
      ["author-lines", 400],
      ["network-markers", 410],
    ].forEach(([name, zIndex]) => {
      map.createPane(name).style.zIndex = zIndex;
    });

    const markerLayer = L.layerGroup().addTo(map);
    const coauthorLineLayer = L.layerGroup().addTo(map);
    const authorLineLayer = L.layerGroup().addTo(map);
    const styles = getComputedStyle(document.documentElement);
    const networkMarker = styles.getPropertyValue("--network-marker").trim();
    const networkLink = styles.getPropertyValue("--network-link").trim();
    const maximumCoauthorLinks = 750;

    for (
      let year = data.metadata.last_year;
      year >= data.metadata.first_year;
      year -= 1
    ) {
      yearSelect.insertAdjacentHTML("beforeend", `<option value="${year}">${year}</option>`);
    }

    summary.innerHTML = `
      <strong>${pluralise(data.metadata.mapped_collaborators, "mapped collaborator")}</strong>
      <span>${pluralise(data.metadata.mapped_institutions, "institution")}</span>
      <span>${pluralise(data.metadata.collaboration_links, "institution link")}</span>
      <span>${pluralise(data.metadata.matched_publications, "CV publication")}</span>
      <span>Updated ${escapeHtml(data.metadata.generated_on)}</span>
    `;

    let firstRender = true;
    const render = () => {
      markerLayer.clearLayers();
      coauthorLineLayer.clearLayers();
      authorLineLayer.clearLayers();
      const query = search.value.trim().toLocaleLowerCase();
      const minimumPublications = Number(minimum.value);
      const selectedYear = yearSelect.value;
      minimumValue.textContent = minimumPublications;
      const visibleLocations = [];

      data.locations.forEach((location, locationIndex) => {
        const locationText = [
          location.institution,
          location.city,
          location.region,
          location.country,
        ]
          .filter(Boolean)
          .join(" ")
          .toLocaleLowerCase();
        const locationMatches = !query || locationText.includes(query);
        const collaborators = location.collaborators.filter((collaborator) => {
          const meetsMinimum = collaborator.shared_publications >= minimumPublications;
          const meetsYear =
            selectedYear === "all" ||
            (collaborator.first_year <= Number(selectedYear) &&
              collaborator.last_year >= Number(selectedYear));
          const meetsSearch =
            locationMatches || collaborator.name.toLocaleLowerCase().includes(query);
          return meetsMinimum && meetsYear && meetsSearch;
        });

        if (!collaborators.length) {
          return;
        }
        visibleLocations.push({ ...location, collaborators, locationIndex });
      });

      visibleLocations.sort(
        (left, right) =>
          right.collaborators.length - left.collaborators.length ||
          left.institution.localeCompare(right.institution),
      );

      const bounds = [];
      visibleLocations.forEach((location) => {
        const count = location.collaborators.length;
        const radius = Math.min(28, 5 + Math.sqrt(count) * 2.2);
        const marker = L.circleMarker([location.latitude, location.longitude], {
          pane: "network-markers",
          radius,
          color: networkMarker,
          weight: 2,
          fillColor: networkMarker,
          fillOpacity: 0.72,
        });
        const collaborators = location.collaborators
          .slice(0, 12)
          .map(
            (collaborator) =>
              `<li>${escapeHtml(collaborator.name)} <small>(${collaborator.shared_publications})</small></li>`,
          )
          .join("");
        const remaining = Math.max(0, count - 12);
        marker.bindPopup(`
          <div class="network-popup">
            <strong>${escapeHtml(location.institution)}</strong>
            <span>${escapeHtml([location.city, location.country].filter(Boolean).join(", "))}</span>
            <p>${pluralise(count, "visible collaborator")}</p>
            <ol>${collaborators}</ol>
            ${remaining ? `<small>and ${remaining.toLocaleString()} more</small>` : ""}
          </div>
        `);
        marker.addTo(markerLayer);
        bounds.push([location.latitude, location.longitude]);

        if (showLines.checked) {
          L.polyline(
            [
              [data.home.latitude, data.home.longitude],
              [location.latitude, location.longitude],
            ],
            {
              pane: "author-lines",
              color: networkLink,
              weight: Math.min(4, 0.6 + Math.log2(count + 1) * 0.55),
              opacity: 0.3,
              dashArray: "3 6",
              interactive: false,
            },
          ).addTo(authorLineLayer);
        }
      });

      const visibleLocationIndexes = new Set(
        visibleLocations.map((location) => location.locationIndex),
      );
      const matchingConnections = showLines.checked
        ? data.connections
            .map((connection) => {
              const selectedYearCount =
                selectedYear === "all"
                  ? connection.shared_publications
                  : (connection.year_counts.find(
                      ([year]) => year === Number(selectedYear),
                    )?.[1] ?? 0);
              return { ...connection, selectedYearCount };
            })
            .filter(
              (connection) =>
                connection.shared_publications >= minimumPublications &&
                connection.selectedYearCount > 0 &&
                visibleLocationIndexes.has(connection.source) &&
                visibleLocationIndexes.has(connection.target),
            )
        : [];
      const degrees = new Map();
      matchingConnections.forEach((connection) => {
        degrees.set(connection.source, (degrees.get(connection.source) ?? 0) + 1);
        degrees.set(connection.target, (degrees.get(connection.target) ?? 0) + 1);
      });
      const rankedConnections = matchingConnections.sort(
        (left, right) =>
          (degrees.get(right.source) ?? 0) +
            (degrees.get(right.target) ?? 0) -
            (degrees.get(left.source) ?? 0) -
            (degrees.get(left.target) ?? 0) ||
          Math.min(degrees.get(right.source) ?? 0, degrees.get(right.target) ?? 0) -
            Math.min(degrees.get(left.source) ?? 0, degrees.get(left.target) ?? 0) ||
          right.selectedYearCount - left.selectedYearCount,
      );
      const selectedConnections = new Map();
      const bestConnectionByLocation = new Map();
      rankedConnections.forEach((connection) => {
        if (!bestConnectionByLocation.has(connection.source)) {
          bestConnectionByLocation.set(connection.source, connection);
        }
        if (!bestConnectionByLocation.has(connection.target)) {
          bestConnectionByLocation.set(connection.target, connection);
        }
      });
      bestConnectionByLocation.forEach((connection) => {
        selectedConnections.set(`${connection.source}:${connection.target}`, connection);
      });
      for (const connection of rankedConnections) {
        if (selectedConnections.size >= maximumCoauthorLinks) {
          break;
        }
        selectedConnections.set(`${connection.source}:${connection.target}`, connection);
      }
      const renderedConnections = [...selectedConnections.values()].slice(
        0,
        maximumCoauthorLinks,
      );

      renderedConnections.forEach((connection) => {
        const sourceLocation = data.locations[connection.source];
        const targetLocation = data.locations[connection.target];
        const line = L.polyline(
          [
            [sourceLocation.latitude, sourceLocation.longitude],
            [targetLocation.latitude, targetLocation.longitude],
          ],
          {
            pane: "coauthor-lines",
            color: networkLink,
            weight: Math.min(4, 0.7 + Math.log2(connection.selectedYearCount + 1) * 0.65),
            opacity: 0.32,
          },
        ).addTo(coauthorLineLayer);
        line.bindTooltip(`
          <strong>${escapeHtml(sourceLocation.institution)}</strong>
          &harr;
          <strong>${escapeHtml(targetLocation.institution)}</strong><br>
          ${pluralise(connection.selectedYearCount, "shared publication")}
          ${selectedYear === "all" ? "" : ` in ${selectedYear}`}
        `);
      });

      results.innerHTML = visibleLocations.length
        ? visibleLocations
            .slice(0, 10)
            .map(
              (location, index) => `
                <button type="button" data-network-location="${index}">
                  <strong>${escapeHtml(location.institution)}</strong>
                  <span>${escapeHtml([location.city, location.country].filter(Boolean).join(", "))}</span>
                  <small>${pluralise(location.collaborators.length, "collaborator")}</small>
                </button>
              `,
            )
            .join("")
        : "<p>No locations match the current filters.</p>";

      results.querySelectorAll("[data-network-location]").forEach((button) => {
        button.addEventListener("click", () => {
          const location = visibleLocations[Number(button.dataset.networkLocation)];
          map.flyTo([location.latitude, location.longitude], 7);
        });
      });

      const visibleCollaborators = visibleLocations.reduce(
        (total, location) => total + location.collaborators.length,
        0,
      );
      const connectionStatus = showLines.checked
        ? ` ${pluralise(renderedConnections.length, "coauthor link")} shown${
            matchingConnections.length > maximumCoauthorLinks
              ? ` (${maximumCoauthorLinks.toLocaleString()} selected from ${matchingConnections.length.toLocaleString()} matching links to connect as many institutions as possible)`
              : ""
          }.`
        : "";
      status.textContent = `${pluralise(visibleCollaborators, "collaborator")} shown across ${pluralise(
        visibleLocations.length,
        "location",
      )}.${connectionStatus} Marker size represents the number of visible collaborators.`;

      if (bounds.length && (firstRender || query)) {
        map.fitBounds(bounds, { padding: [30, 30], maxZoom: 5 });
      }
      firstRender = false;
    };

    [search, minimum, yearSelect, showLines].forEach((control) => {
      control.addEventListener("input", render);
      control.addEventListener("change", render);
    });
    render();
  };

  initialiseNetwork().catch((error) => {
    summary.textContent = "Collaboration data unavailable";
    status.textContent = error.message;
    networkExplorer.classList.add("network-explorer--error");
  });
}
