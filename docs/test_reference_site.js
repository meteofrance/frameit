/* Run in a freshly loaded reference homepage's browser console. */
(async () => {
    function assert(condition, message) {
        if (!condition) throw Error(message);
    }
    async function waitFor(condition) {
        for (let attempt = 0; attempt < 150; attempt++) {
            if (condition()) return;
            await new Promise(resolve => setTimeout(resolve, 20));
        }
        throw Error("Reference view did not become ready");
    }

    const root = new URL(document.documentElement.dataset.content_root, location.href);
    assert(document.querySelector(".home-page"), "Start from the reference homepage");
    assert(!performance.getEntriesByType("resource").some(entry =>
        /reference-(search|issues)\.json/.test(entry.name)), "Reference data loaded before search");
    const dialog = document.getElementById("site-search");
    const query = document.getElementById("site-search-query");
    document.getElementById("open-site-search").click();
    try {
        query.value = "[E1201]";
        query.dispatchEvent(new Event("input", {bubbles: true}));
        await waitFor(() => document.querySelector(".site-search-result"));
        assert(document.querySelector(".site-search-result").href ===
            new URL("troubleshooting.html#e1201", root).href, "Exact error code lost search priority");
        query.value = "missing files";
        query.dispatchEvent(new Event("input", {bubbles: true}));
        assert(document.querySelector(".site-search-result").href ===
            new URL("troubleshooting.html#e1201", root).href, "Symptom alias did not find its issue");
    } finally {
        dialog.close();
    }

    const frame = document.createElement("iframe");
    frame.style.cssText = "position:absolute;width:320px;height:640px;left:-1000px;";
    async function load(path) {
        const loaded = new Promise(resolve => frame.onload = resolve);
        frame.src = new URL(path, root).href;
        if (!frame.isConnected) document.body.append(frame);
        await loaded;
        await waitFor(() => !frame.contentDocument.getElementById("explorer")?.hidden);
        return frame.contentDocument;
    }
    function checkTutorialLink(overview, link, outline, target) {
        assert(link?.href === new URL(target, root).href, "Full tutorial points to the wrong article");
        overview.scrollIntoView({block: "start"});
        const box = link.getBoundingClientRect();
        assert(box.top >= 0 && box.bottom <= frame.contentWindow.innerHeight &&
            box.width >= 24 && box.height >= 24 &&
            box.bottom <= outline.getBoundingClientRect().top,
            "Full tutorial link is not visible before the outline");
    }
    try {
        let doc = await load("yaml.html?q=unrelated#polar-policy");
        assert(!doc.getElementById("polar-policy").hidden &&
            doc.getElementById("key-query").value === "", "Explicit key link lost to a conflicting filter");
        doc = await load("troubleshooting.html#e1201");
        const panel = doc.getElementById("issue-panel");
        assert(!panel.hidden && doc.getElementById("issue-code").textContent === "E1201",
            "Error deep link did not open its detail");
        const title = doc.getElementById("issue-title").getBoundingClientRect();
        assert(title.top >= 0 && title.bottom <= frame.contentWindow.innerHeight,
            "The requested issue was opened outside the viewport");
        doc.body.click();
        assert(!panel.hidden, "Outside click closed the selected issue");
        doc.getElementById("e1201").click();
        assert(panel.hidden, "Reselecting an issue did not close it");

        doc = await load("getting-started.html#first-run");
        const firstRun = doc.getElementById("first-run");
        checkTutorialLink(firstRun, firstRun.querySelector('a[href="getting_started/first_run.html"]'),
            firstRun.querySelector(".step-list"), "getting_started/first_run.html");
        for (const [id, target] of [
            ["fixed-region", "task_guides/fixed_region.html"],
            ["hpc", "getting_started/hpc.html"],
        ]) {
            doc = await load(`guides.html#${id}`);
            checkTutorialLink(doc.getElementById("guide-panel"), doc.getElementById("guide-full-reference"),
                doc.getElementById("guide-steps"), target);
        }
    } finally {
        frame.remove();
    }
    return {referenceSite: "passed"};
})();
