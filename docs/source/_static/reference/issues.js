import { data, element, put, relatedKeys, setAction, normalize, searchRank, mountExplorer, updateLocation, loadJson, showFallback } from "./common.js";

const { issueAreas } = data;

function issueRank(query, issue) {
    return searchRank(query, {
        title: issue.title,
        exact: issue.code,
        aliases: [`${issue.kind} ${issue.code}`, ...issue.aliases, ...issue.keys.map(id => data.keys[id].path)],
        text: `${issueAreas[issue.area]} ${issue.text}`,
    });
}

function showIssues(issues) {
    const list = document.getElementById("issue-list");
    const query = document.getElementById("issue-query");
    const area = document.getElementById("issue-area");
    const kind = document.getElementById("issue-kind");
    const panel = document.getElementById("issue-panel");
    const prompt = document.getElementById("issue-prompt");
    const links = new Map();
    let selected = null;
    let matching = [];

    function closeIssue() {
        const previous = links.get(selected);
        selectIssue(null);
        if (links.has(location.hash.slice(1))) updateLocation(location.pathname + location.search);
        if (previous && !previous.hidden) previous.focus();
        else query.focus();
    }

    function closeSelected(event, id) {
        if (selected !== id || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        closeIssue();
    }

    for (const [id, issue] of Object.entries(issues)) {
        const link = element("a", undefined, "issue-link");
        link.href = `#${id}`;
        link.id = id;
        link.setAttribute("aria-controls", "issue-panel");
        link.setAttribute("aria-expanded", "false");
        const label = issue.kind === "error" ? `Error ${issue.code}` :
            issue.kind === "warning" ? `Warning ${issue.code}` : issue.code;
        link.append(element("span", label, "issue-badge " + (issue.kind === "symptom" ? "" : `${issue.kind}-code`)), element("span", issue.title));
        link.addEventListener("click", event => closeSelected(event, id));
        list.append(link);
        links.set(id, link);
    }
    const quickLinks = [...document.querySelectorAll(".quick-links a[href^='#']")]
        .filter(link => links.has(link.hash.slice(1)));
    for (const link of quickLinks) {
        link.setAttribute("aria-controls", "issue-panel");
        link.setAttribute("aria-expanded", "false");
        link.addEventListener("click", event => closeSelected(event, link.hash.slice(1)));
    }

    function selectIssue(id, reveal = false) {
        selected = id;
        for (const [other, link] of links) {
            link.setAttribute("aria-expanded", String(other === id));
            if (other === id) link.setAttribute("aria-current", "location");
            else link.removeAttribute("aria-current");
        }
        for (const link of quickLinks) link.setAttribute("aria-expanded", String(link.hash === `#${id}`));
        panel.hidden = !id;
        prompt.hidden = Boolean(id) || !matching.length;
        if (!id) return;
        const issue = issues[id];
        const active = links.get(id).getBoundingClientRect();
        const bounds = list.getBoundingClientRect();
        if (active.top < bounds.top) list.scrollTop -= bounds.top - active.top;
        if (active.bottom > bounds.bottom) list.scrollTop += active.bottom - bounds.bottom;
        put("issue-topic", issueAreas[issue.area]);
        put("issue-code", issue.code);
        put("issue-kind-label", issue.kind === "symptom" ? "" :
            issue.kind === "error" ? "Error" : "Warning");
        document.getElementById("issue-code").className = "issue-badge " + (issue.kind === "symptom" ? "" : `${issue.kind}-code`);
        put("issue-title", issue.title);
        const heading = document.getElementById("issue-title");
        heading.setAttribute("aria-label", `${issue.kind === "symptom" ? "Symptom" : issue.code}: ${issue.title}`);
        // The body is generated from the checked, local Sphinx article.
        const body = document.getElementById("issue-body");
        body.innerHTML = issue.body;
        for (const block of body.querySelectorAll("pre, .highlighttable, div.math")) block.tabIndex = 0;
        relatedKeys(document.getElementById("issue-keys"), issue.keys);
        document.getElementById("issue-related-section").hidden = !issue.keys.length;
        setAction("issue-next", issue.next);
        setAction("issue-source", [`Full article: ${issueAreas[issue.area]} →`, issue.source]);
        if (reveal) heading.focus();
    }
    function syncUrl(push = false) {
        const url = new URL(location.href);
        for (const [name, value] of [["area", area.value], ["kind", kind.value], ["q", query.value.trim()]]) {
            if (value) url.searchParams.set(name, value);
            else url.searchParams.delete(name);
        }
        if (!selected && links.has(url.hash.slice(1))) url.hash = "";
        updateLocation(url, push);
    }

    function filter(updateUrl = true) {
        const ranked = [];
        const counts = {error: 0, warning: 0, symptom: 0};
        const requestedCode = normalize(query.value).match(/^(?:(?:error|warning) )?([ew]\d{4})$/)?.[1].toUpperCase();
        for (const [id, link] of links) {
            const issue = issues[id];
            const rank = issueRank(query.value, issue);
            const visible = Number.isFinite(rank) && (!area.value || issue.area === area.value) &&
                (!kind.value || issue.kind === kind.value) &&
                (!requestedCode || issue.code === requestedCode);
            link.hidden = !visible;
            if (visible) {
                ranked.push({id, rank});
                counts[issue.kind]++;
            }
        }
        matching = ranked.sort((left, right) => left.rank - right.rank).map(item => item.id);
        for (const id of matching) list.append(links.get(id));
        if (updateUrl) list.scrollTop = 0;
        put("issue-count", `${matching.length} of ${links.size} documented issues · ${counts.error} errors · ${counts.warning} warnings · ${counts.symptom} symptoms`);
        document.getElementById("issue-empty").hidden = matching.length !== 0;
        const cleared = selected !== null && !matching.includes(selected);
        if (!matching.includes(selected)) selectIssue(null);
        if (updateUrl) syncUrl(cleared);
    }

    function resetFilters() {
        query.value = "";
        area.value = "";
        kind.value = "";
    }

    function restore(reveal = false) {
        const params = new URLSearchParams(location.search);
        area.value = params.get("area") || "";
        kind.value = params.get("kind") || "";
        query.value = params.get("q") || "";
        filter(false);
        const id = location.hash.slice(1);
        if (!links.has(id)) {
            selectIssue(null);
            const target = document.getElementById(id);
            const overview = document.getElementById("troubleshooting-overview");
            if (target && overview.contains(target)) {
                overview.open = true;
                if (reveal) target.scrollIntoView({block: "start"});
            }
            syncUrl();
            return;
        }
        if (links.get(id).hidden) {
            resetFilters();
            filter(false);
        }
        selectIssue(id, reveal);
        syncUrl();
    }

    restore(true);
    query.addEventListener("input", () => filter());
    area.addEventListener("change", () => filter());
    kind.addEventListener("change", () => filter());
    document.getElementById("issue-clear").addEventListener("click", () => {
        resetFilters();
        filter();
        query.focus();
    });
    document.getElementById("issue-close").addEventListener("click", closeIssue);
    document.getElementById("issue-search-form").addEventListener("submit", event => {
        event.preventDefault();
        if (matching.length === 1 && selected !== matching[0]) location.hash = matching[0];
    });
    window.addEventListener("hashchange", () => restore(true));
    window.addEventListener("popstate", () => restore(true));
}

loadJson("reference-issues.json")
    .then(issues => mountExplorer(() => showIssues(issues)))
    .catch(showFallback);
