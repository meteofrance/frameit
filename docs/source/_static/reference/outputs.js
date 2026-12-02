import { data, element, put, relatedKeys, normalize, matchesFilename, fieldRank, matchesQuery, mountExplorer, updateLocation } from "./common.js";

const { outputs } = data;

function showOutputs() {
    const list = document.getElementById("output-list");
    const query = document.getElementById("output-query");
    const panel = document.getElementById("output-panel");
    const prompt = document.getElementById("output-prompt");
    const links = new Map();
    const fieldLists = new Map();
    let selected = null;
    let selectedField = null;

    for (const [id, output] of Object.entries(outputs)) {
        const link = element("a", undefined, "output-link");
        link.id = id;
        link.href = `#${id}`;
        link.setAttribute("aria-controls", "output-panel");
        link.append(element("code", output.file), element("span", output.title), element("small", output.kind));
        link.addEventListener("click", event => {
            if (selected !== id || selectedField !== null || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            selectOutput(null);
            syncLocation();
        });
        const fieldList = element("ul", undefined, "key-preview-list output-match-list");
        fieldList.setAttribute("role", "list");
        fieldList.hidden = true;
        list.append(link, fieldList);
        links.set(id, link);
        fieldLists.set(id, fieldList);
    }

    function selectOutput(id, fieldIndex = null, reveal = false) {
        selected = id;
        selectedField = fieldIndex;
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
            detail.append(element("span", `Dimensions/type: ${dimensions} · Units: ${units}`, "output-field-contract"), element("p", meaning));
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
        const term = query.value.trim();
        const hasTerms = Boolean(normalize(term));
        const records = Object.entries(outputs).map(([id, output]) => {
            const fields = hasTerms ? output.fields.flatMap(([name, dimensions, units, meaning, aliases], index) => {
                const names = [...name.split(/\s*[/,]\s*/), ...(aliases || [])];
                let rank = Infinity;
                let label = name;
                for (const candidate of names) {
                    const candidateRank = fieldRank(term, candidate);
                    if (candidateRank < rank) {
                        rank = candidateRank;
                        label = candidate;
                    }
                }
                const matches = Number.isFinite(rank) || matchesQuery(term, [...names, dimensions, units, meaning].join(" "));
                return matches ? [{index, name: label, rank}] : [];
            }) : [];
            const fileMatch = hasTerms && matchesFilename(term, output.file);
            const matching = fileMatch || fields.length > 0 || matchesQuery(term, [
                output.title, output.file, output.kind, output.format, output.description, output.note,
            ].join(" "));
            return {id, fileMatch, matching, fields};
        });
        const bestRank = Math.min(...records.flatMap(record => record.fields.map(field => field.rank)));
        const exactOnly = Number.isFinite(bestRank) || records.some(record => record.fileMatch);
        const visible = new Map();
        let fieldCount = 0;
        for (const record of records) {
            const {id} = record;
            const fields = exactOnly
                ? record.fields.filter(field => Number.isFinite(field.rank) && field.rank === bestRank)
                : record.fields;
            const show = exactOnly ? record.fileMatch || fields.length > 0 : record.matching;
            links.get(id).hidden = !show;
            const fieldList = fieldLists.get(id);
            fieldList.replaceChildren(...fields.map(field => {
                const item = element("li");
                const link = element("a", undefined, "output-field-link");
                link.href = `#${id}--${field.index}`;
                link.append(element("code", field.name));
                item.append(link);
                return item;
            }));
            fieldList.hidden = fields.length === 0;
            if (show) {
                visible.set(id, fields);
                fieldCount += fields.length;
            }
        }
        const fieldStatus = fieldCount ? ` · ${fieldCount} matching field${fieldCount === 1 ? "" : "s"}` : "";
        put("output-count", `${visible.size} of ${links.size} output records${fieldStatus}`);
        document.getElementById("output-empty").hidden = visible.size !== 0;
        return visible;
    }

    function syncLocation(push = false) {
        const url = new URL(location.href);
        if (query.value.trim()) url.searchParams.set("q", query.value.trim());
        else url.searchParams.delete("q");
        if (selected) url.hash = selectedField === null ? selected : `${selected}--${selectedField}`;
        else if (links.has(url.hash.slice(1).split("--")[0])) url.hash = "";
        updateLocation(url, push);
    }

    function openRequested() {
        query.value = new URLSearchParams(location.search).get("q") || "";
        const [id, index] = location.hash.slice(1).split("--");
        const visible = filter();
        if (!links.has(id)) {
            selectOutput(null);
            syncLocation();
            return;
        }
        const fieldIndex = index !== undefined && /^\d+$/.test(index) && Number(index) < outputs[id].fields.length
            ? Number(index) : null;
        if (!visible.has(id) || (query.value.trim() && fieldIndex !== null &&
            !visible.get(id).some(field => field.index === fieldIndex))) {
            query.value = "";
            filter();
        }
        selectOutput(id, fieldIndex, true);
        syncLocation();
    }

    openRequested();
    window.addEventListener("load", () => {
        if (selected && selectedField === null && document.activeElement === links.get(selected)) {
            panel.scrollIntoView({block: "start"});
            document.getElementById("output-title").focus({preventScroll: true});
        }
    }, {once: true});
    query.addEventListener("input", () => {
        const previous = selected;
        const previousField = selectedField;
        const visible = filter();
        if (selected && !visible.has(selected)) selectOutput(null);
        else if (selectedField !== null && query.value.trim() &&
            !visible.get(selected).some(field => field.index === selectedField)) selectOutput(selected);
        syncLocation(selected !== previous || selectedField !== previousField);
    });
    window.addEventListener("hashchange", openRequested);
    window.addEventListener("popstate", openRequested);
}

mountExplorer(showOutputs);
