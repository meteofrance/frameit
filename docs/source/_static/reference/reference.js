import { data, element, put, relatedKeys, matchesPath, matchesQuery, mountExplorer, updateLocation, revealFragment } from "./common.js";
import { researchReferences } from "./research.js";

const { topics, keys } = data;

function showOutput(link, id) {
    link.hidden = !id;
    if (!id) return;
    link.href = `outputs.html#${id}`;
    link.textContent = `Output: ${data.outputLabels?.[id] || id.replaceAll("-", " ")} →`;
}

function showAtlas() {
    for (const group of ["polar", "grid"]) {
        document.getElementById(`${group}-references`).append(researchReferences(group));
    }
    const nodes = [...document.querySelectorAll("[data-topic]")];
    const heading = document.getElementById("topic-title");
    const panel = document.getElementById("topic-panel");
    const prompt = document.getElementById("atlas-prompt");
    const keyList = document.getElementById("topic-keys");
    let selected = null;

    function selectTopic(id, reveal = false) {
        selected = id;
        for (const node of nodes) {
            node.setAttribute("aria-pressed", String(node.dataset.topic === id));
        }
        panel.hidden = !id;
        prompt.hidden = Boolean(id);
        if (!id) return;
        const topic = topics[id];
        put("topic-stage", topic.stage);
        put("topic-title", topic.title);
        put("topic-status", topic.status);
        put("topic-description", topic.description);
        put("topic-note", topic.note);
        const action = document.getElementById("topic-reference");
        action.textContent = topic.next[0] + " →";
        action.href = topic.next[1];
        document.getElementById("topic-full-reference").href = topic.reference;
        showOutput(document.getElementById("topic-output"), topic.output);
        relatedKeys(keyList, topic.keys);
        const bounds = heading.getBoundingClientRect();
        if (reveal && (bounds.top < 0 || bounds.bottom > window.innerHeight)) heading.focus();
    }

    function openRequested() {
        const requested = new URLSearchParams(location.search).get("topic");
        selectTopic(Object.hasOwn(topics, requested) ? requested : null, location.hash !== "#map-title");
    }

    openRequested();
    revealFragment();
    window.addEventListener("load", () => {
        if (selected && location.hash === "#topic-panel" && document.activeElement === document.body) heading.focus();
    }, {once: true});
    for (const node of nodes) {
        node.setAttribute("aria-controls", "topic-panel");
        node.addEventListener("click", () => {
            const id = selected === node.dataset.topic ? null : node.dataset.topic;
            const url = new URL(location.href);
            if (id) url.searchParams.set("topic", id);
            else url.searchParams.delete("topic");
            url.hash = id ? "topic-panel" : "";
            history.pushState(null, "", url);
            selectTopic(id, true);
        });
    }
    window.addEventListener("popstate", openRequested);
    window.addEventListener("hashchange", openRequested);
}

function showYaml() {
    const tree = document.getElementById("key-tree");
    const query = document.getElementById("key-query");
    const links = new Map();
    const branches = new Map([["", tree]]);
    const heading = document.getElementById("key-title");
    const panel = document.getElementById("key-panel");
    const prompt = document.getElementById("key-prompt");
    let selected = null;

    for (const [id, key] of Object.entries(keys)) {
        const segments = key.path.split(".");
        let prefix = "";
        for (const segment of segments.slice(0, -1)) {
            const next = prefix ? `${prefix}.${segment}` : segment;
            if (!branches.has(next)) {
                const disclosure = element("details");
                const branch = element("div", undefined, "tree-branch");
                disclosure.append(element("summary", `${segment}:`), branch);
                branches.get(prefix).append(disclosure);
                branches.set(next, branch);
            }
            prefix = next;
        }
        const link = element("a", undefined, "key-link");
        link.href = `#${id}`;
        link.id = id;
        link.setAttribute("aria-label", `${segments.at(-1)}: ${key.path}`);
        link.setAttribute("aria-controls", "key-panel");
        link.append(element("code", `${segments.at(-1)}:`), element("small", key.type));
        link.addEventListener("click", event => {
            if (selected === id && event.button === 0 && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
                event.preventDefault();
                heading.focus();
            }
        });
        branches.get(prefix).append(link);
        links.set(id, link);
    }

    function filter() {
        const entries = Object.entries(keys);
        const exact = entries.filter(([, key]) => matchesPath(query.value, key.path));
        const matching = exact.length ? exact : entries.filter(([, key]) =>
            matchesQuery(query.value, [
                key.path, key.title, key.description, key.type, key.default, key.scope, key.note,
                ...key.choices.flatMap(([value, meaning]) => [value, meaning]), key.keywords || "",
            ].join(" "))
        );
        const matches = new Set(matching.map(([id]) => id));
        for (const [id, link] of links) {
            link.hidden = !matches.has(id);
        }
        for (const group of tree.querySelectorAll("details")) {
            group.hidden = !group.querySelector(".key-link:not([hidden])");
            if (query.value.trim() && !group.hidden) group.open = true;
        }
        put("filter-status", `${matches.size} of ${links.size} common keys`);
        document.getElementById("no-keys").hidden = matches.size !== 0;
        put("key-prompt-text", query.value.trim()
            ? "Select a matching key to see its values and default."
            : "Filter or expand the configuration tree to see a key's values, default, example and related settings.");
        if (!matches.size) put("key-prompt-text", "Change the search or open the complete configuration reference.");
        return matches;
    }

    function selectKey(id, reveal = false) {
        selected = id;
        panel.hidden = !id;
        prompt.hidden = Boolean(id);
        for (const [otherId, other] of links) {
            if (otherId === id) {
                other.setAttribute("aria-current", "location");
                other.lastElementChild.textContent = "Selected";
            } else {
                other.removeAttribute("aria-current");
                other.lastElementChild.textContent = keys[otherId].type;
            }
        }
        if (!id) return;
        const key = keys[id];
        const link = links.get(id);
        for (let group = link.closest("details"); group; group = group.parentElement.closest("details")) {
            group.open = true;
        }
        put("key-topic", topics[key.topic].title + " / Key reference");
        put("key-status", key.status);
        put("key-title", key.title);
        put("key-path", key.path);
        put("key-description", key.description);
        put("key-type", key.type);
        put("key-default", key.default);
        put("key-scope", key.scope);
        put("key-example", key.example);
        put("key-note", key.note);
        put("copy-status", "");
        document.getElementById("key-choices").replaceChildren(...key.choices.map(([value, meaning, destination]) => {
            const row = element("div", undefined, "choice-row");
            const term = element("dt");
            if (destination) {
                const link = element("a", value);
                link.href = destination;
                term.append(link);
            } else {
                term.textContent = value;
            }
            row.append(term, element("dd", meaning));
            return row;
        }));
        const related = key.related || topics[key.topic].keys.filter(other => other !== id).slice(0, 3);
        document.getElementById("related-keys").replaceChildren(...related.map(other => {
            const row = element("li");
            const relatedLink = element("a", keys[other].title);
            relatedLink.href = `#${other}`;
            row.append(relatedLink);
            return row;
        }));
        const next = key.next || topics[key.topic].next;
        const action = document.getElementById("key-reference");
        action.textContent = next[0] + " →";
        action.href = next[1];
        document.getElementById("key-full-reference").href = key.reference;
        document.getElementById("key-atlas").href = `atlas.html?topic=${key.topic}#topic-panel`;
        showOutput(document.getElementById("key-output"), key.output || topics[key.topic].output);
        if (reveal) heading.focus();
    }

    function syncLocation(push = false) {
        const url = new URL(location.href);
        if (query.value.trim()) url.searchParams.set("q", query.value.trim());
        else url.searchParams.delete("q");
        if (selected) url.hash = selected;
        else if (links.has(url.hash.slice(1))) url.hash = "";
        updateLocation(url, push);
    }

    function openRequested() {
        query.value = new URLSearchParams(location.search).get("q") || "";
        const requested = location.hash.slice(1);
        const id = links.has(requested) ? requested : null;
        const matches = filter();
        if (id && !matches.has(id)) {
            query.value = "";
            filter();
        }
        selectKey(id, Boolean(id));
        syncLocation();
    }

    openRequested();
    window.addEventListener("load", () => {
        // Initial native fragment navigation can refocus the tree link after rendering.
        if (selected && document.activeElement === links.get(selected)) {
            panel.scrollIntoView({block: "start"});
            heading.focus({preventScroll: true});
        }
    }, {once: true});
    query.addEventListener("input", () => {
        const matches = filter();
        const cleared = selected !== null && !matches.has(selected);
        if (cleared) selectKey(null);
        syncLocation(cleared);
    });
    window.addEventListener("hashchange", openRequested);
    window.addEventListener("popstate", openRequested);
    document.getElementById("copy-example").addEventListener("click", async () => {
        try {
            await navigator.clipboard.writeText(keys[selected].example);
            put("copy-status", "YAML fragment copied.");
        } catch {
            const range = document.createRange();
            range.selectNodeContents(document.getElementById("key-example"));
            window.getSelection().removeAllRanges();
            window.getSelection().addRange(range);
            put("copy-status", "Clipboard unavailable. The fragment is selected for manual copying.");
        }
    });
}

mountExplorer(document.getElementById("topic-panel") ? showAtlas : showYaml);
