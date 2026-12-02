import { data, element, put, relatedKeys, scientificFigure, mountExplorer, revealFragment } from "./common.js";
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
    const grid = document.getElementById("method-grid");
    const cards = new Map();
    for (const [id, method] of Object.entries(methods)) {
        const card = element("article", undefined, "panel method-card");
        card.id = id;
        const header = element("div", undefined, "key-top");
        const maturity = element("span", method.maturity, "tag" + (method.maturity === "Experimental" || method.maturity === "Beta" ? " experimental" : ""));
        const availability = element("span", "", "availability");
        const title = element("h3", method.title);
        title.tabIndex = -1;
        const selector = element("span", undefined, "method-selector");
        selector.append(element("code", method.selector));
        header.append(selector, maturity, availability);
        const description = element("p", method.summary);
        const details = element("details", undefined, "method-details");
        const optional = element("div", undefined, "method-expanded");
        optional.append(factsList([
            ["Centre", method.centre],
            ["Model/format candidates", method.formats.map(pair => pair.replace("/", " · ")).join(", ")],
            ...method.details,
        ]));
        if (researchGroups[id].papers.length) {
            optional.append(element("h4", "Research references"), researchReferences(id));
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
        optional.append(element("h4", "Configuration"), related);
        const guide = element("a", method.guideLabel || "Related task guide →", "text-link");
        guide.href = method.guide;
        const fullReference = element("a", "Full method record →", "text-link");
        fullReference.href = method.source;
        const actions = element("div", undefined, "panel-actions");
        actions.append(fullReference, guide);
        optional.append(actions);
        details.append(element("summary", "Compatibility, method & limitations"), optional);
        card.append(title, header, description, factsList([
            ["Inputs", method.inputs],
        ]), researchSummary(id), details);
        grid.append(card);
        cards.set(id, {card, availability, details, title});
    }
    function filter() {
        let count = 0;
        for (const [id, entry] of cards) {
            const candidate = methods[id].formats.some(pair => {
                const [name, input] = pair.split("/");
                return (!model.value || name === model.value) && (!format.value || input === format.value);
            });
            if (candidate) count++;
            entry.card.hidden = onlyCandidates.checked && !candidate;
            entry.availability.hidden = !model.value && !format.value;
            entry.availability.textContent = candidate ? "Candidate · checks required" : "Unavailable for selection";
            entry.availability.classList.toggle("unavailable", !candidate);
        }
        put("method-count", `${count} of ${cards.size} methods or centre providers are candidates`);
        document.getElementById("method-empty").hidden = !onlyCandidates.checked || count > 0;
    }
    function openRequested() {
        const entry = cards.get(location.hash.slice(1));
        if (!entry) return;
        if (entry.card.hidden) {
            onlyCandidates.checked = false;
            filter();
        }
        entry.details.open = true;
        entry.title.focus();
    }
    model.addEventListener("change", filter);
    format.addEventListener("change", filter);
    onlyCandidates.addEventListener("change", filter);
    filter();
    openRequested();
    window.addEventListener("hashchange", openRequested);
}

mountExplorer(() => {
    showMethods();
    document.getElementById("polar-references").append(researchReferences("polar"));
    document.getElementById("grid-references").append(researchReferences("grid"));
    revealFragment();
});
