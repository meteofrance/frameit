import { data, element } from "./common.js";

const { researchPapers, researchGroups } = data;

function paperLink(id, fullTitle = false) {
    const [citation, title, doi] = researchPapers[id];
    const link = element("a", fullTitle ? `${citation} — ${title}` : citation);
    link.href = `https://doi.org/${doi}`;
    return link;
}

export function researchSummary(group) {
    const summary = element("p", undefined, "research-summary");
    const record = researchGroups[group];
    summary.append(record.note);
    if (!record.papers.length) return summary;
    const label = group === "best_track" ? "Related research: " :
        record.papers.length === 1 ? "Method reference: " : "Research references: ";
    summary.append(" ", element("strong", label));
    record.papers.forEach(([id], index) => {
        if (index) summary.append(" · ");
        summary.append(paperLink(id));
    });
    return summary;
}

export function researchReferences(group, includeNote = true) {
    const block = element("div", undefined, "research-references");
    const record = researchGroups[group];
    if (includeNote) block.append(element("p", record.note, "small-text"));
    if (record.papers.length) {
        const list = element("ul", undefined, "key-preview-list");
        list.setAttribute("role", "list");
        for (const [id, context] of record.papers) {
            const item = element("li");
            item.append(paperLink(id, true), element("p", context, "reference-context"));
            list.append(item);
        }
        block.append(list);
    }
    return block;
}
