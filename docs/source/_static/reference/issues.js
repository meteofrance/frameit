import { data, element, put, relatedKeys, setAction, matchesQuery, mountExplorer, replaceLocation, loadJson, showFallback } from "./common.js";

const { issueAreas } = data;

function issueSearchText(issue) {
    return [issue.code, issue.title, issueAreas[issue.area], issue.text, ...issue.aliases].join(" ");
}

function showIssues(issues) {
    const list = document.getElementById("issue-list");
    const query = document.getElementById("issue-query");
    const area = document.getElementById("issue-area");
    const kind = document.getElementById("issue-kind");
    const panel = document.getElementById("issue-panel");
    const prompt = document.getElementById("issue-prompt");
    const quickLinks = [...document.querySelectorAll(".quick-links a[href^='#']")];
    const links = new Map();
    let selected = null;

    function closeIssue() {
        selectIssue(null);
        if (links.has(location.hash.slice(1))) replaceLocation(location.pathname + location.search);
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
        link.append(element("span", issue.code, "issue-badge " + (issue.kind === "symptom" ? "" : `${issue.kind}-code`)), element("span", issue.title));
        link.addEventListener("click", event => closeSelected(event, id));
        list.append(link);
        links.set(id, link);
    }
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
        prompt.hidden = Boolean(id);
        if (!id) return;
        const issue = issues[id];
        const active = links.get(id).getBoundingClientRect();
        const bounds = list.getBoundingClientRect();
        if (active.top < bounds.top) list.scrollTop -= bounds.top - active.top;
        if (active.bottom > bounds.bottom) list.scrollTop += active.bottom - bounds.bottom;
        put("issue-topic", issueAreas[issue.area]);
        put("issue-code", issue.code);
        document.getElementById("issue-code").className = "issue-badge " + (issue.kind === "symptom" ? "" : `${issue.kind}-code`);
        put("issue-title", issue.title);
        // The body is generated from the checked, local Sphinx article.
        document.getElementById("issue-body").innerHTML = issue.body;
        relatedKeys(document.getElementById("issue-keys"), issue.keys);
        document.getElementById("issue-related-section").hidden = !issue.keys.length;
        setAction("issue-next", issue.next);
        document.getElementById("issue-source").href = issue.source;
        if (reveal) document.getElementById("issue-title").focus();
    }
    function filter() {
        const matching = [];
        const counts = {error: 0, warning: 0, symptom: 0};
        const requestedCode = query.value.trim().replace(/^\[|\]$/g, "").toUpperCase();
        const exactCode = /^[EW]\d{4}$/.test(requestedCode);
        for (const [id, link] of links) {
            const issue = issues[id];
            const visible = (!area.value || issue.area === area.value) &&
                (!kind.value || issue.kind === kind.value) &&
                (exactCode ? issue.code === requestedCode :
                    matchesQuery(query.value, issueSearchText(issue)));
            link.hidden = !visible;
            if (visible) {
                matching.push(id);
                counts[issue.kind]++;
            }
        }
        put("issue-count", `${matching.length} of ${links.size} documented issues · ${counts.error} errors · ${counts.warning} warnings · ${counts.symptom} symptoms`);
        document.getElementById("issue-empty").hidden = matching.length !== 0;
        if (selected && !matching.includes(selected)) closeIssue();
        const url = new URL(location.href);
        for (const [name, value] of [["area", area.value], ["kind", kind.value], ["q", query.value.trim()]]) {
            if (value) url.searchParams.set(name, value);
            else url.searchParams.delete(name);
        }
        replaceLocation(url);
    }

    function openRequested(reveal = false) {
        const id = location.hash.slice(1);
        if (!links.has(id)) {
            if (!id) selectIssue(null);
            const target = document.getElementById(id);
            const overview = document.getElementById("troubleshooting-overview");
            if (target && overview.contains(target)) {
                overview.open = true;
                if (reveal) target.scrollIntoView({block: "start"});
            }
            return;
        }
        if (links.get(id).hidden) {
            query.value = "";
            area.value = "";
            kind.value = "";
            filter();
        }
        selectIssue(id, reveal);
    }

    const params = new URLSearchParams(location.search);
    area.value = params.get("area") || "";
    kind.value = params.get("kind") || "";
    query.value = params.get("q") || "";
    filter();
    openRequested(true);
    query.addEventListener("input", filter);
    area.addEventListener("change", filter);
    kind.addEventListener("change", filter);
    window.addEventListener("hashchange", () => openRequested(true));
}

loadJson("reference-issues.json")
    .then(issues => mountExplorer(() => showIssues(issues)))
    .catch(showFallback);
