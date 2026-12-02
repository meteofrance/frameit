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
    return text.toLowerCase().normalize("NFKD").replace(/\p{M}/gu, "")
        .match(/[\p{L}\p{N}]+/gu)?.join(" ") || "";
}

export function matchesQuery(query, text) {
    const words = normalize(text).split(" ");
    return normalize(query).split(" ").every(term => words.some(word => word.startsWith(term)));
}

function lookupName(query) {
    return query.trim().toLowerCase().replace(/^[`"'[(]+|[`"'\]):;,!?.]+$/g, "");
}

export function matchesPath(query, path) {
    const requested = lookupName(query).split(".");
    const declared = path.toLowerCase().split(".");
    const placeholder = part => /^<[^>]+>$/.test(part);
    return declared.length > 1 && requested.length === declared.length &&
        declared.some(part => !placeholder(part)) &&
        declared.every((part, index) => part === requested[index] ||
            (placeholder(part) && /^[^\s.]+$/.test(requested[index])));
}

export function fieldRank(query, name) {
    const value = normalize(query);
    if (!value) return Infinity;
    if (value === normalize(name)) return 0;
    if (matchesPath(query, name)) return 1;
    const template = name.match(/^<(?:field|native-dimension)>_(.+)$/);
    if (!template) return Infinity;
    const suffix = template[1].toLowerCase();
    const requested = lookupName(query);
    if (requested.length > suffix.length + 1 && !/\s/.test(requested) &&
        requested.endsWith(`_${suffix}`)) return 1;
    return value === normalize(suffix) ? 2 : Infinity;
}

export function matchesFilename(query, file) {
    const name = lookupName(query).split("/").at(-1);
    const patterns = file.toLowerCase().split(" / ").map(part => part.split("/").at(-1));
    return patterns.some(pattern => {
        if (pattern.startsWith(".")) pattern = patterns[0].replace(/\.[^.]+$/, pattern);
        if (name === pattern) return true;
        if (!pattern.includes(">")) return false;
        const suffix = pattern.slice(pattern.lastIndexOf(">") + 1);
        return Boolean(suffix) && (name === suffix.slice(1) || name.endsWith(suffix));
    });
}

export function searchRank(query, {title, exact = "", aliases = [], text = "", field = false, file = false}) {
    const value = normalize(query);
    if (!value) return 5;
    const names = [title, exact, ...aliases];
    if (names.some(name => normalize(name) === value)) return 0;
    if (names.some(name => matchesPath(query, name)) || (file && matchesFilename(query, title))) return 1;
    if (field) {
        const rank = Math.min(...names.map(name => fieldRank(query, name)));
        if (Number.isFinite(rank)) return rank;
    }
    if (names.some(name => normalize(name).startsWith(value))) return 3;
    if (matchesQuery(query, names.join(" "))) return 4;
    return matchesQuery(query, [text, ...names].join(" ")) ? 5 : Infinity;
}

export function updateLocation(url, push = false) {
    const target = new URL(url, location.href);
    if (target.href === location.href) return;
    if (push) history.pushState(null, "", target);
    else history.replaceState(null, "", target);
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
