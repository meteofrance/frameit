import { element, put, normalize, searchRank, loadJson, revealFragment } from "./common.js";

function fitNavigation() {
    const menu = document.getElementById("site-menu");
    const toggle = document.getElementById("site-menu-toggle");
    const inner = document.querySelector(".header-inner");
    const nativePopover = "popover" in HTMLElement.prototype;
    let width = 0;
    let rootSize = "";

    function positionMenu() {
        const bounds = toggle.getBoundingClientRect();
        const gap = 8;
        const below = Math.max(0, innerHeight - bounds.bottom - gap);
        const above = Math.max(0, bounds.top - gap);
        const openAbove = below < 160 && above > below;
        menu.style.setProperty("--menu-top", `${bounds.bottom + gap}px`);
        menu.style.setProperty("--menu-bottom", `${innerHeight - bounds.top + gap}px`);
        menu.style.setProperty("--menu-space", `${openAbove ? above : below}px`);
        menu.toggleAttribute("data-above", openAbove);
    }

    function update() {
        const nextWidth = inner.clientWidth;
        const nextSize = getComputedStyle(document.documentElement).fontSize;
        if (nextWidth === width && nextSize === rootSize) return;
        width = nextWidth;
        rootSize = nextSize;
        const wasOpen = nativePopover ? menu.matches(":popover-open") :
            !toggle.hidden && !menu.hidden;
        // Measure the single navigation row at its natural width.
        menu.removeAttribute("popover");
        menu.hidden = false;
        toggle.hidden = true;
        inner.classList.add("measure-navigation");
        const fits = inner.scrollWidth <= inner.clientWidth;
        inner.classList.remove("measure-navigation");
        toggle.hidden = fits;
        if (!fits && nativePopover) {
            menu.setAttribute("popover", "auto");
            if (wasOpen) menu.showPopover();
        } else if (!fits) {
            menu.hidden = !wasOpen;
            toggle.setAttribute("aria-expanded", String(wasOpen));
        }
    }

    if (!nativePopover) {
        toggle.addEventListener("click", () => {
            menu.hidden = !menu.hidden;
            toggle.setAttribute("aria-expanded", String(!menu.hidden));
        });
    } else {
        menu.addEventListener("beforetoggle", event => {
            if (event.newState === "open") positionMenu();
        });
        window.addEventListener("resize", () => {
            if (menu.matches(":popover-open")) positionMenu();
        });
    }
    update();
    new ResizeObserver(update).observe(inner);
}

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
        fallbackUrl.searchParams.set("q", value);
        fallback.href = fallbackUrl.href;
        if (!entries) return;
        const matches = normalize(value) ? entries.map(entry => ({
            entry, rank: searchRank(value, {
                ...entry, field: entry.kind === "Output field", file: entry.kind === "Output",
                text: `${entry.detail} ${entry.kind} ${entry.terms || ""}`,
            }),
        })).filter(match => Number.isFinite(match.rank))
            .sort((left, right) => left.rank - right.rank).map(match => match.entry) : [];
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
            const empty = element("li", "No matching entry. Try a shorter term or ", "empty-state");
            const link = element("a", "search full articles");
            link.href = fallback.href;
            empty.append(link, ".");
            results.append(empty);
        }
        results.scrollTop = 0;
    }

    async function openSearch() {
        if (!dialog.open) dialog.showModal();
        render();
        if (entries) {
            query.focus();
            return;
        }
        put("site-search-count", "Loading documentation search…");
        try {
            pending ??= loadJson("reference-search.json");
            entries = await pending;
            render();
        } catch (error) {
            pending = undefined;
            put("site-search-count", "Search data could not load. Use Search full articles.");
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
        const first = results.querySelector("a");
        if (first) first.click();
        else if (!entries && !pending && query.value.trim()) fallback.click();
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

if (document.getElementById("site-menu")) fitNavigation();
if (document.getElementById("site-search")) showUniversalSearch();
if (document.getElementById("open-citation")) showCitation();
for (const block of document.querySelectorAll(".doc-article pre, .doc-article .highlighttable, .doc-article div.math")) {
    block.tabIndex = 0;
}
for (const wrapper of document.querySelectorAll(".table-scroll")) {
    wrapper.tabIndex = 0;
    wrapper.setAttribute("role", "region");
    const caption = wrapper.querySelector("caption")?.textContent;
    wrapper.setAttribute("aria-label", caption?.trim() || "Scrollable table");
}
const outline = document.getElementById("article-outline");
outline?.classList.add("is-sticky");
outline?.addEventListener("click", event => {
    if (event.target.closest("a[href^='#']")) outline.open = false;
});
revealFragment();
window.addEventListener("hashchange", revealFragment);
