export const data = JSON.parse(document.getElementById("explorer-data")?.textContent || "{}");

export function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
}

export function put(id, text) {
    document.getElementById(id).textContent = text;
}

export function normalize(text) {
    return text.toLowerCase().replace(/[._<>-]+/g, " ").replace(/[\[\]]/g, "").trim().replace(/\s+/g, " ");
}

export function matchesQuery(query, text) {
    const searchable = normalize(text);
    return normalize(query).split(" ").every(term => searchable.includes(term));
}

export function replaceLocation(url) {
    const target = new URL(url, location.href);
    if (target.href !== location.href) history.replaceState(null, "", target);
}

export async function loadJson(filename) {
    const response = await fetch(new URL(`../${filename}`, import.meta.url), {cache: "no-cache"});
    if (!response.ok) throw new Error(`Could not load ${filename}: HTTP ${response.status}`);
    return response.json();
}

export function keyLink(id) {
    const link = element("a", data.keys[id].title);
    link.href = `yaml.html#${id}`;
    return link;
}

export function relatedKeys(target, identifiers) {
    target.replaceChildren(...identifiers.map(id => {
        const row = element("li");
        row.append(keyLink(id), element("code", data.keys[id].path));
        return row;
    }));
}

export function scientificFigure(specification) {
    const [filename, width, height, alt, caption] = specification;
    const figure = element("figure", undefined, "scientific-figure");
    const link = element("a");
    const image = element("img");
    link.href = `_static/figures/${filename}`;
    image.src = link.href;
    image.width = Math.round(width);
    image.height = Math.round(height);
    image.alt = alt;
    image.loading = "lazy";
    link.append(image);
    figure.append(link, element("figcaption", caption));
    return figure;
}

export function setAction(id, [label, href]) {
    const link = document.getElementById(id);
    link.textContent = label;
    link.href = href;
}

export function showFallback(error) {
    const fallback = document.getElementById("explorer-fallback");
    if (fallback) fallback.querySelector("p").textContent =
        "The interactive view could not load. Read the complete documentation for a topic:";
    console.error(error);
}

export function mountExplorer(initialize) {
    const explorer = document.getElementById("explorer");
    const fallback = document.getElementById("explorer-fallback");
    fallback.remove();
    explorer.hidden = false;
    try {
        initialize();
    } catch (error) {
        explorer.replaceWith(fallback);
        showFallback(error);
    }
}

export function revealFragment() {
    const id = location.hash.slice(1);
    const target = document.getElementById(id);
    let opened = false;
    for (let details = target?.closest("details"); details; details = details.parentElement.closest("details")) {
        if (!details.open) {
            details.open = true;
            opened = true;
        }
    }
    if (opened) target.scrollIntoView({block: "start"});
}
