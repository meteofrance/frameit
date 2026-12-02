import { data, element, put, relatedKeys, scientificFigure, mountExplorer, updateLocation, revealFragment } from "./common.js";
import { researchSummary, researchReferences } from "./research.js";

const { methods, researchGroups } = data;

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
    const model = document.getElementById("method-model");
    const format = document.getElementById("method-format");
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
        details.append(element("summary", "Method details and configuration"), optional);
        card.append(titleRow, header, description, factsList([
            ["Inputs", method.inputs],
            ...method.details.filter(([name]) => leadingFacts.has(name)),
        ]));
        if (!provider) card.append(researchSummary(id));
        card.append(actions, details);
        (provider ? centreGrid : trackerGrid).append(card);
        cards.set(id, {card, availability, details, title});
        details.addEventListener("toggle", () => {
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
        const filtering = Boolean(model.value || format.value);
        for (const [id, entry] of cards) {
            const candidate = methods[id].formats.some(pair => {
                const [name, input] = pair.split("/");
                return (!model.value || name === model.value) && (!format.value || input === format.value);
            });
            if (candidate) count++;
            entry.card.hidden = onlyCandidates.checked && !candidate;
            if (entry.card.hidden) entry.details.open = false;
            if (!entry.card.hidden) shown++;
            entry.availability.hidden = !filtering;
            entry.availability.textContent = candidate ? "Model/format match · checks required" : "Unavailable for selection";
            entry.availability.classList.toggle("unavailable", !candidate);
        }
        const matchStatus = filtering ? `; ${count} match input filters` : "";
        put("method-count", `Showing ${shown} of ${cards.size} centre providers and trackers${matchStatus}.`);
        document.getElementById("method-empty").hidden = shown !== 0;
        centreGrid.parentElement.hidden = !centreGrid.querySelector(".method-card:not([hidden])");
        trackerGrid.parentElement.hidden = !trackerGrid.querySelector(".method-card:not([hidden])");
        const url = new URL(location.href);
        for (const [name, value] of [["model", model.value], ["format", format.value], ["candidates", onlyCandidates.checked ? "1" : ""]]) {
            if (value) url.searchParams.set(name, value);
            else url.searchParams.delete(name);
        }
        const cleared = !keepRequested && cards.get(url.hash.slice(1))?.card.hidden;
        if (cleared) {
            activeId = null;
            url.hash = "";
        }
        updateLocation(url, cleared);
    }

    function openRequested() {
        const params = new URLSearchParams(location.search);
        for (const [control, name] of [[model, "model"], [format, "format"]]) {
            const value = params.get(name) || "";
            control.value = [...control.options].some(option => option.value === value) ? value : "";
        }
        onlyCandidates.checked = params.get("candidates") === "1";
        const requested = location.hash.slice(1);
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
    model.addEventListener("change", () => filter());
    format.addEventListener("change", () => filter());
    onlyCandidates.addEventListener("change", () => filter());
    openRequested();
    window.addEventListener("load", () => {
        if (activeId && document.activeElement === document.body) cards.get(activeId).title.focus();
    }, {once: true});
    window.addEventListener("hashchange", openRequested);
    window.addEventListener("popstate", openRequested);
}

mountExplorer(() => {
    showMethods();
    document.getElementById("polar-references").append(researchReferences("polar"));
    document.getElementById("grid-references").append(researchReferences("grid"));
    revealFragment();
});
