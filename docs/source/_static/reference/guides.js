import { data, element, put, relatedKeys, scientificFigure, setAction, matchesQuery, mountExplorer, replaceLocation } from "./common.js";

const { guides, guideAreas, keys } = data;

function guideIcon(id) {
    const svgNamespace = "http://www.w3.org/2000/svg";
    const icon = document.createElementNS(svgNamespace, "svg");
    icon.setAttribute("class", "guide-icon");
    icon.setAttribute("viewBox", "0 0 32 32");
    icon.setAttribute("aria-hidden", "true");
    icon.setAttribute("focusable", "false");
    const symbol = document.createElementNS(svgNamespace, "use");
    symbol.setAttribute("href", `#guide-icon-${id}`);
    icon.append(symbol);
    return icon;
}

function showGuides() {
    const list = document.getElementById("guide-list");
    const query = document.getElementById("guide-query");
    const panel = document.getElementById("guide-panel");
    const prompt = document.getElementById("guide-prompt");
    const wheel = document.getElementById("guide-wheel");
    const results = document.getElementById("guide-results");
    const links = new Map();
    const categoryButtons = new Map();
    const categoryIcons = {
        selection: "field-selection", centres: "calculate-track", products: "polar-sampling",
        coupled: "coupled-inputs", resources: "storage-and-resources", diagnostics: "best-track-comparison",
    };
    let activeArea = "";
    let selected = null;

    for (const [id, guide] of Object.entries(guides)) {
        const link = element("a", undefined, "guide-link");
        link.href = `#${id}`;
        link.id = id;
        link.setAttribute("aria-controls", "guide-panel");
        link.append(guideIcon(id), element("span", guide.title, "guide-title"), element("small", guideAreas[guide.area], "guide-area"));
        link.addEventListener("click", event => {
            if (selected !== id || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            selectGuide(null);
            filter();
        });
        list.append(link);
        links.set(id, link);
    }
    for (const [index, [area, title]] of Object.entries(guideAreas).entries()) {
        const button = element("button", undefined, "wheel-category");
        button.type = "button";
        button.dataset.area = area;
        button.style.setProperty("--wheel-angle", `${index * 60}deg`);
        button.setAttribute("aria-pressed", "false");
        button.setAttribute("aria-controls", "guide-results");
        const count = Object.values(guides).filter(guide => guide.area === area).length;
        button.append(guideIcon(categoryIcons[area]), element("strong", title), element("small", `${count} ${count === 1 ? "task" : "tasks"}`));
        button.addEventListener("click", () => {
            activeArea = activeArea === area ? "" : area;
            selectGuide(null);
            filter();
        });
        wheel.append(button);
        categoryButtons.set(area, button);
    }

    function selectGuide(id, reveal = false) {
        selected = id;
        for (const [other, link] of links) {
            if (other === id) link.setAttribute("aria-current", "location");
            else link.removeAttribute("aria-current");
        }
        panel.hidden = !id;
        prompt.hidden = Boolean(id);
        if (!id) return;
        const guide = guides[id];
        put("guide-topic", guideAreas[guide.area] + " / Task outline");
        put("guide-title", guide.title);
        put("guide-description", guide.description);
        document.getElementById("guide-figure").replaceChildren(...(guide.figure ? [scientificFigure(guide.figure)] : []));
        document.getElementById("guide-steps").replaceChildren(...guide.steps.map(step => element("li", step)));
        put("guide-command", guide.command);
        document.getElementById("guide-command-section").hidden = !guide.command;
        put("guide-note", guide.note);
        relatedKeys(document.getElementById("guide-keys"), guide.keys);
        setAction("guide-next", guide.next || ["Explore the related setting →", `yaml.html#${guide.keys[0]}`]);
        document.getElementById("guide-full-reference").href = guide.source;
        if (reveal) document.getElementById("guide-title").focus();
    }

    function guideMatches(guide) {
        return matchesQuery(query.value, [guide.title, guideAreas[guide.area], guide.description, guide.note, ...guide.keys.map(key => keys[key].path)].join(" "));
    }

    function filter() {
        const matching = [];
        for (const [id, link] of links) {
            const guide = guides[id];
            const visible = (!activeArea || guide.area === activeArea) && guideMatches(guide);
            link.hidden = !visible;
            if (visible) matching.push(id);
        }
        for (const [area, button] of categoryButtons) {
            button.setAttribute("aria-pressed", String(area === activeArea));
        }
        wheel.toggleAttribute("data-active", Boolean(activeArea));
        if (activeArea) wheel.style.setProperty("--wheel-turn", categoryButtons.get(activeArea).style.getPropertyValue("--wheel-angle"));
        put("wheel-count", matching.length);
        const browsing = Boolean(activeArea || query.value.trim());
        results.hidden = !browsing;
        put("guide-results-title", activeArea ? guideAreas[activeArea] : "Matching tasks");
        put("guide-count", `${matching.length} of ${links.size} task guides`);
        document.getElementById("guide-empty").hidden = matching.length !== 0;
        if (selected && !matching.includes(selected)) selectGuide(null);
        put("guide-prompt-title", browsing ? "Select a task" : "Choose a category");
        put("guide-prompt-text", browsing
            ? "Open a task to see its steps, example command and related settings. Select it again to close the detail."
            : "The wheel groups the worked tasks by scientific objective. Search above to find a task across the categories.");
        const url = new URL(location.href);
        if (activeArea) url.searchParams.set("area", activeArea);
        else url.searchParams.delete("area");
        if (query.value.trim()) url.searchParams.set("q", query.value.trim());
        else url.searchParams.delete("q");
        if (selected || links.has(url.hash.slice(1))) url.hash = selected || "";
        replaceLocation(url);
    }

    function openRequested(reveal = false) {
        const params = new URLSearchParams(location.search);
        const area = params.get("area");
        activeArea = categoryButtons.has(area) ? area : "";
        query.value = params.get("q") || "";
        const requested = location.hash.slice(1);
        if (links.has(requested)) {
            activeArea = guides[requested].area;
            if (!guideMatches(guides[requested])) query.value = "";
            selectGuide(requested, false);
        } else {
            selectGuide(null);
        }
        filter();
        if (reveal && selected) document.getElementById("guide-title").focus();
    }

    openRequested();
    query.addEventListener("input", filter);
    window.addEventListener("hashchange", () => openRequested(true));
}

mountExplorer(showGuides);
