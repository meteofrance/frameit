import { data, element, put, relatedKeys, matchesQuery, mountExplorer, replaceLocation } from "./common.js";

const { outputs } = data;

function showOutputs() {
    const list = document.getElementById("output-list");
    const query = document.getElementById("output-query");
    const panel = document.getElementById("output-panel");
    const prompt = document.getElementById("output-prompt");
    const links = new Map();
    let selected = null;

    for (const [id, output] of Object.entries(outputs)) {
        const link = element("a", undefined, "output-link");
        link.id = id;
        link.href = `#${id}`;
        link.setAttribute("aria-controls", "output-panel");
        link.append(element("code", output.file), element("span", output.title), element("small", output.kind));
        link.addEventListener("click", event => {
            if (selected !== id || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            selectOutput(null);
            replaceLocation(location.pathname + location.search);
        });
        list.append(link);
        links.set(id, link);
    }

    function selectOutput(id, fieldIndex = null, reveal = false) {
        selected = id;
        for (const [other, link] of links) {
            if (other === id) link.setAttribute("aria-current", "location");
            else link.removeAttribute("aria-current");
        }
        panel.hidden = !id;
        prompt.hidden = Boolean(id);
        if (!id) return;
        const active = links.get(id).getBoundingClientRect();
        const bounds = list.getBoundingClientRect();
        if (active.top < bounds.top) list.scrollTop -= bounds.top - active.top;
        if (active.bottom > bounds.bottom) list.scrollTop += active.bottom - bounds.bottom;
        const output = outputs[id];
        put("output-kind", output.kind);
        put("output-title", output.title);
        put("output-path", output.file);
        put("output-description", output.description);
        put("output-format", output.format);
        put("output-availability", output.when);
        document.getElementById("output-fields").replaceChildren(...output.fields.map(([name, dimensions, units, meaning], index) => {
            const row = element("div", undefined, "output-field");
            row.id = `${id}--${index}`;
            const label = element("dt");
            label.append(element("code", name));
            const detail = element("dd");
            detail.append(element("span", `${dimensions} · ${units}`, "output-field-contract"), element("p", meaning));
            row.append(label, detail);
            if (index === fieldIndex) {
                row.classList.add("output-field-highlight");
                row.tabIndex = -1;
            }
            return row;
        }));
        put("output-note", output.note);
        document.getElementById("output-reader-section").hidden = !output.reader;
        put("output-reader", output.reader || "");
        relatedKeys(document.getElementById("output-keys"), output.keys);
        document.getElementById("output-related").replaceChildren(...output.related.map(([label, href]) => {
            const row = element("li");
            const link = element("a", label);
            link.href = href;
            row.append(link);
            return row;
        }));
        document.getElementById("output-atlas").href = `atlas.html?topic=${output.topic}#topic-panel`;
        document.getElementById("output-full-reference").href = output.source;
        if (fieldIndex !== null) document.getElementById(`${id}--${fieldIndex}`)?.focus();
        else if (reveal) document.getElementById("output-title").focus();
    }

    function filter() {
        let count = 0;
        for (const [id, link] of links) {
            const output = outputs[id];
            link.hidden = !matchesQuery(query.value, [
                output.title, output.file, output.kind, output.format, output.description,
                ...output.fields.flatMap(([name, dimensions, units, meaning, aliases]) =>
                    [name, dimensions, units, meaning, ...(aliases || name.split(" / "))]), output.note,
            ].join(" "));
            if (!link.hidden) count++;
        }
        put("output-count", `${count} of ${links.size} output records`);
        document.getElementById("output-empty").hidden = count !== 0;
        const url = new URL(location.href);
        if (query.value.trim()) url.searchParams.set("q", query.value.trim());
        else url.searchParams.delete("q");
        if (selected && links.get(selected).hidden) {
            selectOutput(null);
            url.hash = "";
        }
        replaceLocation(url);
    }

    function openRequested(reveal = false) {
        const [id, index] = location.hash.slice(1).split("--");
        if (!links.has(id)) {
            selectOutput(null);
            return;
        }
        if (links.get(id).hidden) {
            query.value = "";
            filter();
        }
        const fieldIndex = index !== undefined && /^\d+$/.test(index) && Number(index) < outputs[id].fields.length
            ? Number(index) : null;
        selectOutput(id, fieldIndex, reveal);
    }

    query.value = new URLSearchParams(location.search).get("q") || "";
    filter();
    openRequested();
    query.addEventListener("input", filter);
    window.addEventListener("hashchange", () => openRequested(true));
}

mountExplorer(showOutputs);
