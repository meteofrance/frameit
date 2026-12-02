import { element, put, normalize, loadJson, revealFragment } from "./common.js";

function showUniversalSearch() {
    const trigger = document.getElementById("open-site-search");
    const dialog = document.getElementById("site-search");
    const query = document.getElementById("site-search-query");
    const results = document.getElementById("site-search-results");
    const fallback = document.getElementById("full-text-search");
    const root = new URL(document.documentElement.dataset.content_root, location.href);
    const fallbackUrl = new URL(fallback.href);
    let entries;
    let pending;

    function render() {
        const value = query.value.trim();
        const normalized = normalize(value);
        fallbackUrl.searchParams.set("q", value);
        fallback.href = fallbackUrl.href;
        if (!entries) return;
        const terms = normalized.split(" ");
        function rank(entry) {
            if (entry.titleText === normalized || entry.exactText === normalized ||
                entry.aliasText.includes(normalized)) return 0;
            if (entry.titleText.startsWith(normalized)) return 1;
            if (entry.titleText.includes(normalized)) return 2;
            return 3;
        }
        const matches = normalized ? entries.filter(entry =>
            terms.every(term => entry.searchText.includes(term))
        ).sort((left, right) => rank(left) - rank(right)) : [];
        put("site-search-count", value
            ? `${matches.length} matching ${matches.length === 1 ? "entry" : "entries"}`
            : `${entries.length} entries. Start typing to find a result.`);
        results.replaceChildren(...matches.map(entry => {
            const item = element("li");
            const link = element("a", undefined, "site-search-result");
            link.href = new URL(entry.href, root).href;
            const heading = element("div", undefined, "search-result-heading");
            heading.append(element("strong", entry.title), element("span", entry.kind, "search-result-kind"));
            link.append(heading, element("span", entry.detail, "search-result-detail"));
            item.append(link);
            return item;
        }));
        if (value && !matches.length) {
            results.append(element("li", "No matching entry. Try a filename, code or shorter term.", "empty-state"));
        }
        results.scrollTop = 0;
    }

    async function openSearch() {
        if (!dialog.open) dialog.showModal();
        if (entries) {
            render();
            query.focus();
            return;
        }
        put("site-search-count", "Loading documentation search…");
        try {
            // Load and normalize the complete corpus once, on first search.
            pending ??= loadJson("reference-search.json").then(records => records.map(entry => ({
                ...entry,
                titleText: normalize(entry.title),
                exactText: normalize(entry.exact || ""),
                aliasText: (entry.aliases || []).map(normalize),
                searchText: normalize([entry.title, entry.detail, entry.kind, entry.exact || "",
                    entry.terms || "", ...(entry.aliases || [])].join(" ")),
            })));
            entries = await pending;
            render();
        } catch (error) {
            pending = undefined;
            put("site-search-count", "Search data could not load. Use the Sphinx full-text search link below.");
            console.error(error);
        }
    }

    trigger.setAttribute("aria-haspopup", "dialog");
    trigger.setAttribute("aria-controls", dialog.id);
    trigger.addEventListener("click", event => {
        if (event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        openSearch();
    });
    query.addEventListener("input", render);
    document.getElementById("site-search-form").addEventListener("submit", event => {
        event.preventDefault();
        results.querySelector("a")?.click();
    });
    results.addEventListener("click", event => {
        if (event.target.closest("a")) dialog.close();
    });
    document.addEventListener("keydown", event => {
        if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
            event.preventDefault();
            if (!dialog.open) openSearch();
            else query.focus();
        }
    });
    const parameters = new URLSearchParams(location.search);
    if (document.querySelector(".legacy-search-page") && !parameters.has("legacy")) {
        query.value = parameters.get("q") || "";
        openSearch();
    }
}

function showCitation() {
    const trigger = document.getElementById("open-citation");
    const dialog = document.getElementById("citation-dialog");
    const field = document.getElementById("citation-bibtex");
    const button = document.getElementById("copy-citation");
    const status = document.getElementById("citation-status");
    trigger.addEventListener("click", () => {
        status.textContent = "";
        dialog.showModal();
    });
    button.addEventListener("click", async () => {
        try {
            if (navigator.clipboard) {
                await navigator.clipboard.writeText(field.value);
            } else {
                // Plain HTTP previews cannot use the async clipboard API.
                field.focus();
                field.select();
                if (!document.execCommand("copy")) throw new Error("Copy unavailable");
                button.focus({preventScroll: true});
            }
            status.textContent = "BibTeX copied.";
        } catch {
            field.focus();
            field.select();
            status.textContent = "BibTeX selected. Use your device's Copy command.";
        }
    });
}

if (document.getElementById("site-search")) showUniversalSearch();
if (document.getElementById("open-citation")) showCitation();
for (const block of document.querySelectorAll(".doc-article pre, .doc-article .highlighttable, .doc-article div.math")) {
    block.tabIndex = 0;
}
revealFragment();
window.addEventListener("hashchange", revealFragment);
