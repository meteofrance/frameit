import { data, element, put, relatedKeys, scientificFigure, mountExplorer, updateLocation, revealFragment } from "./common.js";
import { researchSummary, researchReferences } from "./research.js";

const { methods, methodInputTypes, researchGroups } = data;

function svgElement(tag, attributes) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    return node;
}

function inputWheel(name, choices, onChange) {
    const wheel = document.getElementById(`method-${name}`);
    const ring = svgElement("svg", {
        class: "wheel-ring", viewBox: "0 0 360 360", "aria-hidden": "true", focusable: "false",
        "shape-rendering": "geometricPrecision",
    });
    const hub = element("div", undefined, "wheel-hub");
    hub.setAttribute("aria-hidden", "true");
    const hubCount = element("strong", "Any");
    const hubLabel = element("small", "input");
    hub.append(hubCount, hubLabel);
    wheel.append(ring, hub);
    const selected = new Set();
    const controls = new Map();
    const step = 2 * Math.PI / Object.keys(choices).length;
    const point = (angle, radius) => [180 + radius * Math.sin(angle), 180 - radius * Math.cos(angle)];
    for (const [index, [value, title]] of Object.entries(choices).entries()) {
        const angle = index * step;
        const start = point(angle - step / 2, 178).join(" ");
        const end = point(angle + step / 2, 178).join(" ");
        const segment = svgElement("path", {
            class: "wheel-segment", d: `M180 180L${start}A178 178 0 0 1 ${end}Z`,
        });
        ring.append(segment);
        const button = element("button", undefined, "wheel-category");
        button.type = "button";
        button.dataset.value = value;
        button.setAttribute("aria-pressed", "false");
        button.setAttribute("aria-controls", "method-grid");
        const [x, y] = point(angle, 115.2);
        button.style.setProperty("--wheel-x", `${x / 3.6}%`);
        button.style.setProperty("--wheel-y", `${y / 3.6}%`);
        const icon = svgElement("svg", {
            class: "guide-icon", viewBox: "0 0 32 32", "aria-hidden": "true", focusable: "false",
        });
        icon.append(svgElement("use", {href: `#method-icon-${value}`}));
        button.append(icon, element("strong", title));
        wheel.append(button);
        button.addEventListener("click", () => {
            if (selected.has(value)) selected.delete(value);
            else selected.add(value);
            onChange();
        });
        segment.addEventListener("click", () => {
            button.focus();
            button.click();
        });
        controls.set(value, {button, segment});
    }
    ring.append(svgElement("circle", {cx: "180", cy: "180", r: "178", fill: "none", stroke: "var(--line)", "stroke-width": "1.2"}));
    return {selected, controls, hubCount, hubLabel};
}

function factsList(pairs) {
    const list = element("dl", undefined, "method-facts");
    for (const [name, description] of pairs) {
        const row = element("div");
        row.append(element("dt", name), element("dd", description));
        list.append(row);
    }
    return list;
}

function showMethods() {
    const wheels = {
        model: inputWheel("model", {arome: "AROME", mesonh: "Meso-NH", nemo: "NEMO", croco: "CROCO"}, filter),
        format: inputWheel("format", {netcdf: "NetCDF", grib: "GRIB", fa: "Native FA"}, filter),
        variable: inputWheel("variable", methodInputTypes, filter),
    };
    const {model, format, variable} = wheels;
    const onlyCandidates = document.getElementById("method-candidates");
    const centreGrid = document.getElementById("centre-grid");
    const trackerGrid = document.getElementById("tracker-grid");
    const cards = new Map();
    const leadingFacts = new Set(["Limits", "Applicability", "Qualification", "Distinction", "Time association"]);
    let activeId = null;
    for (const [id, method] of Object.entries(methods)) {
        const provider = method.maturity === "Centre provider";
        const card = element("article", undefined, "panel method-card");
        card.id = id;
        const header = element("div", undefined, "key-top");
        const maturity = element("span", method.maturity, "tag" + (method.maturity === "Experimental" || method.maturity === "Beta" ? " experimental" : ""));
        const availability = element("span", "", "availability");
        const title = element("h4", method.title);
        title.tabIndex = -1;
        const titleRow = element("div", undefined, "topic-heading");
        const fullReference = element("a", "Read full method record →", "primary button-link full-tutorial-link");
        fullReference.href = method.source;
        titleRow.append(title, fullReference);
        const selector = element("span", undefined, "method-selector");
        selector.append(element("code", method.selector));
        header.append(selector, maturity, availability);
        const description = element("p", method.summary);
        const details = element("details", undefined, "method-details");
        const optional = element("div", undefined, "method-expanded");
        optional.append(factsList([
            ["Centre", method.centre],
            ["Supported model/format combinations", method.formats.map(pair => pair.replace("/", " · ")).join(", ")],
            ...method.details.filter(([name]) => !leadingFacts.has(name)),
        ]));
        if (researchGroups[id].papers.length) {
            optional.append(element("h5", "Research references"), researchReferences(id, false));
        } else if (provider) {
            optional.append(researchReferences(id));
        }
        if (id === "multifield_vortex") {
            const implementation = element("a", "Inspected NOAA reference implementation (v1.3.0)");
            implementation.href = "https://github.com/NOAA-EMC/TC_tracker/tree/2aadeb97bef5bc1885631ff83ebb305ddcaca9eb";
            optional.append(implementation);
        }
        if (method.figure) optional.append(scientificFigure(method.figure));
        const related = element("ul", undefined, "key-preview-list");
        related.setAttribute("role", "list");
        relatedKeys(related, method.keys);
        optional.append(element("h5", "Configuration"), related);
        const guide = element("a", method.guideLabel || "Related task guide →", "text-link");
        guide.href = method.guide;
        const actions = element("div", undefined, "panel-actions");
        actions.append(guide);
        const summary = element("summary", "Method details and configuration");
        const cue = element("span", "Expand", "method-detail-cue");
        cue.setAttribute("aria-hidden", "true");
        summary.append(" ", cue);
        details.append(summary, optional);
        card.append(titleRow, header, description, factsList([
            ["Inputs", method.inputs],
            ...method.details.filter(([name]) => leadingFacts.has(name)),
        ]));
        if (!provider) card.append(researchSummary(id));
        card.append(details, actions);
        (provider ? centreGrid : trackerGrid).append(card);
        cards.set(id, {card, availability, details, title});
        details.addEventListener("toggle", () => {
            cue.textContent = details.open ? "Collapse" : "Expand";
            const url = new URL(location.href);
            if (details.open && !card.hidden) {
                activeId = id;
                if (url.hash === `#${id}`) return;
                url.hash = id;
            } else if (url.hash === `#${id}`) {
                activeId = null;
                url.hash = "";
            } else return;
            history.pushState(null, "", url);
        });
    }
    function filter(keepRequested = false) {
        let count = 0;
        let shown = 0;
        const filtering = Object.values(wheels).some(wheel => wheel.selected.size);
        for (const {selected, controls, hubCount, hubLabel} of Object.values(wheels)) {
            for (const [value, {button, segment}] of controls) {
                const pressed = selected.has(value);
                button.setAttribute("aria-pressed", String(pressed));
                segment.toggleAttribute("data-selected", pressed);
            }
            hubCount.textContent = selected.size || "Any";
            hubLabel.textContent = selected.size ? "selected" : "input";
        }
        for (const [id, entry] of cards) {
            const candidate = methods[id].formats.some(pair => {
                const [name, input] = pair.split("/");
                return (!model.selected.size || model.selected.has(name)) &&
                    (!format.selected.size || format.selected.has(input));
            }) && (!variable.selected.size || methods[id].inputTypes.some(type => variable.selected.has(type)));
            if (candidate) count++;
            entry.card.hidden = onlyCandidates.checked && !candidate;
            if (entry.card.hidden) entry.details.open = false;
            if (!entry.card.hidden) shown++;
            entry.availability.hidden = !filtering;
            entry.availability.textContent = candidate ? "Input match · checks required" : "Outside input filters";
            entry.availability.classList.toggle("unavailable", !candidate);
        }
        const matchStatus = filtering ? ` · ${count} input ${count === 1 ? "match" : "matches"}` : "";
        put("method-count", `Showing ${shown} of ${cards.size} centre providers and trackers${matchStatus}.`);
        document.getElementById("method-empty").hidden = shown !== 0;
        centreGrid.parentElement.hidden = !centreGrid.querySelector(".method-card:not([hidden])");
        trackerGrid.parentElement.hidden = !trackerGrid.querySelector(".method-card:not([hidden])");
        const url = new URL(location.href);
        for (const [name, wheel] of Object.entries(wheels)) {
            url.searchParams.delete(name);
            for (const value of wheel.selected) url.searchParams.append(name, value);
        }
        if (onlyCandidates.checked) url.searchParams.delete("candidates");
        else url.searchParams.set("candidates", "0");
        const cleared = !keepRequested && cards.get(url.hash.slice(1))?.card.hidden;
        if (cleared) {
            activeId = null;
            url.hash = "";
        }
        updateLocation(url, cleared);
    }

    function openRequested() {
        const requested = location.hash.slice(1);
        const relocated = document.getElementById(requested);
        if (relocated?.classList.contains("relocated-reference")) {
            location.replace(relocated.querySelector("a").href);
            return;
        }
        const params = new URLSearchParams(location.search);
        for (const [name, wheel] of Object.entries(wheels)) {
            wheel.selected.clear();
            for (const value of params.getAll(name)) {
                if (wheel.controls.has(value)) wheel.selected.add(value);
            }
        }
        onlyCandidates.checked = params.get("candidates") !== "0";
        if (activeId && activeId !== requested) cards.get(activeId).details.open = false;
        const entry = cards.get(requested);
        activeId = entry ? requested : null;
        filter(true);
        if (!entry) {
            revealFragment();
            return;
        }
        if (entry.card.hidden) {
            onlyCandidates.checked = false;
            filter(true);
        }
        entry.details.open = true;
        entry.title.focus();
    }
    document.getElementById("method-reset").addEventListener("click", () => {
        for (const wheel of Object.values(wheels)) wheel.selected.clear();
        onlyCandidates.checked = true;
        filter();
    });
    onlyCandidates.addEventListener("change", () => filter());
    openRequested();
    window.addEventListener("load", () => {
        if (activeId && document.activeElement === document.body) cards.get(activeId).title.focus();
    }, {once: true});
    window.addEventListener("hashchange", openRequested);
    window.addEventListener("popstate", openRequested);
}

mountExplorer(showMethods);
