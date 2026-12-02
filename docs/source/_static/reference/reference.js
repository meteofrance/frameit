import { data, element, put, relatedKeys, normalize, mountExplorer, replaceLocation } from "./common.js";

const { topics, keys } = data;

function showAtlas() {
    const nodes = [...document.querySelectorAll("[data-topic]")];
    const heading = document.getElementById("topic-title");
    const panel = document.getElementById("topic-panel");
    const prompt = document.getElementById("atlas-prompt");
    const keyList = document.getElementById("topic-keys");
    let selected = null;

    function selectTopic(id, userAction = false) {
        if (userAction && selected === id) id = null;
        selected = id;
        for (const node of nodes) {
            node.setAttribute("aria-pressed", String(node.dataset.topic === id));
        }
        panel.hidden = !id;
        prompt.hidden = Boolean(id);
        if (userAction) {
            const url = new URL(location.href);
            if (id) url.searchParams.set("topic", id);
            else url.searchParams.delete("topic");
            url.hash = "";
            replaceLocation(url);
        }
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
        const output = document.getElementById("topic-output");
        output.hidden = !topic.output;
        if (topic.output) output.href = `outputs.html#${topic.output}`;
        relatedKeys(keyList, topic.keys);
        if (userAction) {
            if (panel.getBoundingClientRect().top > nodes[0].getBoundingClientRect().top + 80) {
                heading.focus();
            }
        }
    }

    const requested = new URLSearchParams(location.search).get("topic");
    selectTopic(Object.hasOwn(topics, requested) ? requested : null);
    for (const node of nodes) {
        node.setAttribute("aria-controls", "topic-panel");
        node.addEventListener("click", () => selectTopic(node.dataset.topic, true));
    }
}

function showYaml() {
    const tree = document.getElementById("key-tree");
    const query = document.getElementById("key-query");
    const links = new Map();
    const branches = new Map([["", tree]]);
    const heading = document.getElementById("key-title");
    let selected = "polar-policy";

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
        link.append(element("code", `${segments.at(-1)}:`), element("small", key.type));
        branches.get(prefix).append(link);
        links.set(id, link);
    }

    function filter() {
        const terms = normalize(query.value).trim().split(/\s+/).filter(Boolean);
        const matches = Object.entries(keys).filter(([, key]) => {
            const searchable = normalize([
                key.path, key.title, key.description, key.type, key.default,
                ...key.choices.flat(), key.keywords || "",
            ].join(" "));
            return terms.every(term => searchable.includes(term));
        }).map(([id]) => id);
        for (const [id, link] of links) {
            link.hidden = !matches.includes(id);
        }
        for (const group of tree.querySelectorAll("details")) {
            group.hidden = !group.querySelector(".key-link:not([hidden])");
            if (terms.length && !group.hidden) group.open = true;
        }
        put("filter-status", `${matches.length} of ${links.size} sample keys`);
        document.getElementById("no-keys").hidden = matches.length !== 0;
        return matches;
    }

    function selectKey(id, userAction = false) {
        const key = keys[id];
        const link = links.get(id);
        selected = id;
        if (link.hidden && location.hash === `#${id}`) {
            query.value = "";
            filter();
            const url = new URL(location.href);
            url.searchParams.delete("q");
            replaceLocation(url);
        }
        for (const [otherId, other] of links) {
            if (otherId === id) {
                other.setAttribute("aria-current", "location");
                other.lastElementChild.textContent = "Selected";
            } else {
                other.removeAttribute("aria-current");
                other.lastElementChild.textContent = keys[otherId].type;
            }
        }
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
        const output = document.getElementById("key-output");
        output.hidden = !topics[key.topic].output;
        if (!output.hidden) output.href = `outputs.html#${topics[key.topic].output}`;
        if (userAction) heading.focus();
    }

    query.value = new URLSearchParams(location.search).get("q") || "";
    const matches = filter();
    const requested = location.hash.slice(1);
    const initial = Object.hasOwn(keys, requested) ? requested : (query.value && matches[0]) || selected;
    selectKey(initial);
    if (query.value && matches.length && !requested) {
        replaceLocation(`#${initial}`);
    }
    query.addEventListener("input", filter);
    window.addEventListener("hashchange", () => {
        const id = location.hash.slice(1);
        if (Object.hasOwn(keys, id)) selectKey(id, true);
    });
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
