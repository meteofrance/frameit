/* Run in a freshly loaded reference homepage's browser console. */
(async () => {
    function assert(condition, message) {
        if (!condition) throw Error(message);
    }
    async function waitFor(condition, message = "Reference view did not become ready") {
        for (let attempt = 0; attempt < 150; attempt++) {
            if (condition()) return;
            await new Promise(resolve => setTimeout(resolve, 20));
        }
        throw Error(message);
    }
    function search(input, value) {
        input.value = value;
        input.dispatchEvent(new Event("input", {bubbles: true}));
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
        checkVisitedColors(document);
        assert(document.querySelector(".site-search-result").href ===
            new URL("troubleshooting.html#e1201", root).href, "Exact error code lost search priority");
        query.value = "missing files";
        query.dispatchEvent(new Event("input", {bubbles: true}));
        assert(document.querySelector(".site-search-result").href ===
            new URL("troubleshooting.html#e1201", root).href, "Symptom alias did not find its issue");
        for (const [term, target] of [
            ["[E1201]:", "troubleshooting.html#e1201"],
            ["Error [E1105]:", "troubleshooting.html#e1105"],
            ["command not found", "troubleshooting.html#the-command-does-not-start"],
            ["no common times", "troubleshooting.html#e1404"],
            ["empty CSV", "troubleshooting.html#w2002"],
            ["sources.atmosphere.files", "yaml.html#source-files"],
            ["sources.mycustomname.files:", "yaml.html#source-files"],
            ["u10_support_fraction", "outputs.html#polar--9"],
            ["geometry_mapped", "outputs.html#polar--8"],
            ["ni_u_source_coordinate", "outputs.html#model-grid--10"],
            ["binding.atmosphere.files", "outputs.html#run-provenance--2"],
            ["longitude_u", "outputs.html#model-grid--4"],
            ["forecast-archive.atmosphere.model_grid.nc", "outputs.html#model-grid"],
            ["`forecast-archive.atmosphere.model_grid.nc`", "outputs.html#model-grid"],
            ["YAML anatomy", "yaml.html"],
            ["Method explorer", "methods.html"],
            ["Tracking methods", "methods.html"],
            ["Polar point sampling and derived wind components", "atlas.html#polar-references"],
            ["Native grid and vector preparation", "atlas.html#grid-references"],
            ["Output explorer", "outputs.html"],
        ]) {
            search(query, term);
            assert(document.querySelector(".site-search-result")?.href ===
                new URL(target, root).href, `Search did not prioritize ${term}`);
        }
        for (const term of ["totallybogus.notreal", "nonsense valid", "totallybogus support fraction"]) {
            search(query, term);
            assert(!document.querySelector(".site-search-result"), `Unknown query matched a field: ${term}`);
        }
    } finally {
        dialog.close();
    }

    const frame = document.createElement("iframe");
    frame.style.cssText = "position:absolute;width:320px;height:640px;left:-1000px;";
    let loadCount = 0;
    async function load(path) {
        const loaded = new Promise((resolve, reject) => {
            const timer = setTimeout(() => reject(Error(`Page did not load: ${path}`)), 15000);
            frame.onload = () => { clearTimeout(timer); resolve(); };
        });
        const url = new URL(path, root);
        url.searchParams.set("view-test", ++loadCount);
        frame.src = url.href;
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
    function checkVisitedColors(doc) {
        // Computed styles intentionally conceal visited history. Exercise the
        // same stylesheet rules with an equivalent synthetic link state.
        const rules = [...doc.styleSheets].flatMap(sheet => [...sheet.cssRules])
            .filter(rule => rule.selectorText?.includes(":visited"));
        const selectors = rules.map(rule => rule.selectorText);
        const links = [...doc.querySelectorAll("a[href]")];
        try {
            rules.forEach((rule, index) => {
                rule.selectorText = selectors[index].replaceAll(":visited", "[data-test-visited]");
            });
            const colors = links.map(link => getComputedStyle(link).color);
            links.forEach(link => link.setAttribute("data-test-visited", ""));
            links.forEach((link, index) => {
                assert(getComputedStyle(link).color === colors[index],
                    `Visited link changed color: ${link.textContent.trim() || link.getAttribute("href")}`);
            });
        } finally {
            rules.forEach((rule, index) => rule.selectorText = selectors[index]);
            links.forEach(link => link.removeAttribute("data-test-visited"));
        }
    }
    try {
        let doc = await load("yaml.html?q=unrelated#polar-policy");
        checkVisitedColors(doc);
        assert(!doc.getElementById("polar-policy").hidden &&
            doc.getElementById("key-query").value === "", "Explicit key link lost to a conflicting filter");
        search(doc.getElementById("key-query"), "output.format");
        assert(doc.getElementById("key-panel").hidden, "Search retained an unrelated YAML key");
        search(doc.getElementById("key-query"), "sources.atmosphere.files");
        assert(!doc.getElementById("source-files").hidden, "Concrete source name did not match YAML path");
        assert(new URL(frame.contentWindow.location.href).searchParams.get("q") ===
            "sources.atmosphere.files", "YAML query did not synchronize with URL");
        for (const [id, target] of [
            ["region-width", "model-grid"], ["region-center", "saved-trajectory"], ["track-product", "track"],
        ]) {
            doc = await load(`yaml.html#${id}`);
            assert(doc.getElementById("key-output").href === new URL(`outputs.html#${target}`, root).href,
                `YAML setting ${id} points to the wrong output`);
        }
        doc = await load("atlas.html?topic=centres#topic-panel");
        checkVisitedColors(doc);
        assert(doc.getElementById("topic-output").href === new URL("outputs.html#saved-trajectory", root).href,
            "Centre providers point to the optional public track instead of saved centres");
        for (const fragment of ["polar-references", "grid-references"]) {
            doc = await load(`atlas.html#${fragment}`);
            const references = doc.getElementById(fragment);
            assert(references?.closest("details")?.open && references.querySelector(".research-references li"),
                `The atlas did not open the relocated ${fragment}`);
            await load(`methods.html#${fragment}`);
            await waitFor(() => frame.contentWindow.location.pathname.endsWith("/atlas.html") &&
                !frame.contentDocument.getElementById("explorer")?.hidden,
                `Old ${fragment} link did not reach the atlas`);
            assert(frame.contentDocument.getElementById(fragment)?.closest("details")?.open,
                "The old method link did not open the relocated reference");
        }
        doc = await load("outputs.html?q=u10_support_fraction");
        checkVisitedColors(doc);
        assert(doc.querySelector('a[href="#polar--9"]:not([hidden])'), "Output search did not link to the field");
        doc = await load("outputs.html?q=center_time");
        assert(doc.getElementById("track").hidden, "Output search matched a description before the actual field");
        for (const [term, target] of [
            ["geometry_mapped", "polar--8"], ["ni_u_source_coordinate", "model-grid--10"],
            ["binding.atmosphere.files", "run-provenance--2"], ["longitude_u", "model-grid--4"],
        ]) {
            search(doc.getElementById("output-query"), term);
            assert(doc.querySelector(`a.output-field-link[href="#${target}"]:not([hidden])`),
                `No direct field result for ${term}`);
            if (term === "geometry_mapped")
                assert(!doc.querySelector('a.output-field-link[href="#polar--7"]'),
                    "The per-field template hid the distinction from the intersection indicator");
        }
        for (const term of ["nonsense valid", "totallybogus support fraction"]) {
            search(doc.getElementById("output-query"), term);
            assert(!doc.querySelector(".output-link:not([hidden])"), `Unknown query matched an output: ${term}`);
        }
        doc = await load("guides.html");
        checkVisitedColors(doc);
        assert(!doc.getElementById("guide-results").hidden &&
            doc.querySelectorAll(".guide-link:not([hidden])").length === 13,
            "Initial task list hides available guides");
        search(doc.getElementById("guide-query"), "staggered");
        assert(!doc.getElementById("scalars-and-vectors").hidden, "Task search omitted a worked exercise");
        doc = await load("troubleshooting.html#e1201");
        checkVisitedColors(doc);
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
        const issueQuery = doc.getElementById("issue-query");
        search(issueQuery, "command not found");
        assert(doc.querySelector(".issue-link:not([hidden])")?.id === "the-command-does-not-start",
            "Symptom search points to an unrelated repair");
        search(issueQuery, "no common times");
        assert(doc.querySelector(".issue-link:not([hidden])")?.id === "e1404",
            "Missing-common-time error is hidden by warning");
        search(issueQuery, "[E1201]:");
        assert(!doc.getElementById("e1201").hidden, "Pasted code with punctuation did not match");
        search(issueQuery, "Error [E1105]:");
        assert(!doc.getElementById("e1105").hidden, "Pasted full error label did not match");
        search(issueQuery, "hang");
        assert(!doc.getElementById("the-job-is-pending-or-the-run-is-quiet").hidden &&
            doc.getElementById("e1809").hidden, "Substring search confused hang with changed");
        doc = await load("troubleshooting.html?q=E1201");
        doc.getElementById("e1201").click();
        await waitFor(() => !doc.getElementById("issue-panel").hidden);
        search(doc.getElementById("issue-query"), "E1601");
        doc.getElementById("e1601").click();
        await waitFor(() => doc.getElementById("issue-code").textContent === "E1601");
        frame.contentWindow.history.back();
        await waitFor(() => !frame.contentWindow.location.hash);
        frame.contentWindow.history.back();
        await waitFor(() => new URL(frame.contentWindow.location.href).searchParams.get("q") === "E1201");
        assert(doc.getElementById("issue-query").value === "E1201" && !doc.getElementById("e1201").hidden,
            "Browser Back did not restore the issue filters");
        assert(!doc.getElementById("issue-panel").hidden &&
            doc.getElementById("issue-code").textContent === "E1201", "Browser Back lost the previous issue selection");

        for (const [page, kind, firstQuery, firstId, nextQuery, nextId, filteredHash] of [
            ["yaml", "key", "region.width_km", "region-width", "output.format", "output-format", ""],
            ["outputs", "output", "run-status.yaml", "run-status", "run-provenance.yaml", "run-provenance", ""],
            ["outputs", "output", "geometry_mapped", "polar--8", "u10_support_fraction", "polar--9", "#polar"],
            ["guides", "guide", "fixed region", "fixed-region", "forecast cycle", "forecast-archive", ""],
        ]) {
            doc = await load(`${page}.html?q=${encodeURIComponent(firstQuery)}`);
            const win = frame.contentWindow;
            const input = doc.getElementById(`${kind}-query`);
            const detail = doc.getElementById(`${kind}-panel`);
            async function choose(id) {
                doc.querySelector(`a[href="#${id}"]`).click();
                await waitFor(() => win.location.hash === `#${id}` && !detail.hidden);
            }
            await choose(firstId);
            search(input, nextQuery);
            assert(win.location.hash === filteredHash, `${page}: filtering left a stale selection`);
            await choose(nextId);
            win.history.back();
            await waitFor(() => win.location.hash === filteredHash, `${page}: Back lost the filtered view`);
            win.history.back();
            await waitFor(() => new URL(win.location.href).searchParams.get("q") === firstQuery,
                `${page}: Back lost the earlier query`);
            assert(win.location.hash === `#${firstId}` && !detail.hidden &&
                doc.querySelector(`#${firstId}[aria-current="location"], #${firstId}.output-field-highlight`),
                `${page}: Back lost the earlier selection`);
            win.history.forward();
            await waitFor(() => new URL(win.location.href).searchParams.get("q") === nextQuery,
                `${page}: Forward lost the later query`);
            win.history.forward();
            await waitFor(() => win.location.hash === `#${nextId}` && !detail.hidden,
                `${page}: Forward lost the later selection`);
        }

        doc = await load("methods.html");
        assert(doc.getElementById("main-title").textContent === "Tracking methods", "Tracking page title is ambiguous");
        assert(!doc.querySelector('section[aria-labelledby="numerical-methods-title"], a[href="#polar-references"], a[href="#grid-references"]'),
            "Tracking methods still contains unrelated sampling or vector references");
        assert(doc.querySelectorAll(".method-wheel").length === 3, "Expected three input filter wheels");
        const slice = (wheel, value) => doc.querySelector(`#method-${wheel} button[data-value="${value}"]`);
        function expectMethods(ids) {
            assert([...doc.querySelectorAll(".method-card:not([hidden])")].map(card => card.id).join() === ids.join(),
                `Expected matching methods: ${ids.join(", ") || "none"}`);
        }
        function toggleSlice(wheel, value) {
            const button = slice(wheel, value);
            assert(button, `Missing ${wheel} slice for ${value}`);
            const pressed = button.getAttribute("aria-pressed");
            button.click();
            assert(button.getAttribute("aria-pressed") !== pressed, "Slice selection did not toggle");
        }
        const allMethods = ["fixed_box", "prescribed_track", "pressure_wind", "pressure_centroid",
            "mslp_centroid", "mvc", "multifield_vortex", "utrack"];
        expectMethods(allMethods);
        toggleSlice("model", "arome");
        toggleSlice("format", "grib");
        toggleSlice("variable", "surface");
        expectMethods(["pressure_wind"]);
        toggleSlice("variable", "altitude");
        expectMethods(["pressure_wind", "pressure_centroid", "multifield_vortex", "utrack"]);
        toggleSlice("variable", "surface");
        expectMethods(["pressure_centroid", "multifield_vortex", "utrack"]);
        toggleSlice("model", "arome");
        toggleSlice("model", "mesonh");
        expectMethods([]);
        assert(!doc.getElementById("method-empty").hidden, "Unsupported model/format pair has no empty-state message");
        toggleSlice("model", "arome");
        expectMethods(["pressure_centroid", "multifield_vortex", "utrack"]);
        assert(new URL(frame.contentWindow.location.href).searchParams.getAll("model").join() === "mesonh,arome",
            "URL lost a selected model");
        toggleSlice("format", "netcdf");
        toggleSlice("variable", "altitude");
        toggleSlice("variable", "vorticity");
        expectMethods(["utrack"]); // The multifield tracker derives vorticity from winds.
        doc.getElementById("method-reset").click();
        expectMethods(allMethods);
        assert(!doc.querySelector('.method-wheel button[aria-pressed="true"]'), "Clear filters left a slice selected");
        assert(doc.documentElement.scrollWidth <= doc.documentElement.clientWidth, "Narrow wheels overflow the page");
        doc.documentElement.style.fontSize = "200%";
        await new Promise(resolve => frame.contentWindow.requestAnimationFrame(() =>
            frame.contentWindow.requestAnimationFrame(resolve)));
        const variableLabel = doc.createRange();
        variableLabel.selectNodeContents(slice("variable", "vorticity").querySelector("strong"));
        assert(variableLabel.getClientRects().length === 1 &&
            doc.documentElement.scrollWidth <= doc.documentElement.clientWidth,
            "Enlarged input labels break within words or overflow");

        doc = await load("methods.html?model=arome&model=mesonh&format=netcdf&variable=surface&variable=vorticity");
        expectMethods(["pressure_wind", "mslp_centroid", "mvc", "utrack"]);
        assert(slice("model", "mesonh").getAttribute("aria-pressed") === "true" &&
            slice("variable", "vorticity").getAttribute("aria-pressed") === "true", "URL did not restore wheel selections");

        frame.style.width = "923px";
        doc = await load("methods.html");
        const wheels = [...doc.querySelectorAll(".method-wheel")];
        assert(wheels.every(wheel => Math.abs(wheel.getBoundingClientRect().top - wheels[0].getBoundingClientRect().top) < 2 &&
            getComputedStyle(wheel.querySelector(".wheel-ring")).display !== "none"), "Desktop wheels are not circular and in one row");
        frame.style.width = "320px";

        doc = await load("methods.html#pressure_wind");
        const method = doc.getElementById("pressure_wind");
        const methodDetails = method.querySelector("details");
        assert(methodDetails.open, "Requested method did not expand");
        assert(methodDetails.compareDocumentPosition(method.querySelector(".panel-actions")) & Node.DOCUMENT_POSITION_FOLLOWING,
            "Method disclosure appears after its related guide");
        toggleSlice("model", "nemo");
        assert(method.hidden && !methodDetails.open, "Filtered method retained expanded details");
        doc.getElementById("method-candidates").click();
        assert(!method.hidden && !methodDetails.open, "Showing all methods restored a stale selection");
        frame.contentWindow.history.back();
        await waitFor(() => frame.contentWindow.location.hash === "#pressure_wind" && methodDetails.open,
            "Browser Back did not restore the selected method");
        doc = await load("methods.html?model=nemo&format=netcdf&candidates=1#utrack");
        assert(!doc.getElementById("utrack").hidden && doc.getElementById("utrack").querySelector("details").open,
            "An explicit method link was hidden by conflicting filters");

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
        function headerPositions(doc) {
            return [".site-navigation", "#open-site-search"].flatMap(selector => {
                const box = doc.querySelector(selector).getBoundingClientRect();
                return [box.left, box.top];
            });
        }
        for (const width of [1260, 923, 320]) {
            frame.style.width = `${width}px`;
            doc = await load("index.html");
            const homePositions = headerPositions(doc);
            const homeInline = doc.getElementById("site-menu-toggle").hidden;
            if (width === 1260) checkVisitedColors(doc);
            doc = await load("methods.html");
            assert(headerPositions(doc).every((value, index) => Math.abs(value - homePositions[index]) < 1) &&
                homeInline === doc.getElementById("site-menu-toggle").hidden,
                `Header navigation shifts between the home and reference pages at ${width}px`);
            if (width === 1260) checkVisitedColors(doc);
        }
        doc = await load("index.html");
        assert(doc.querySelector(".home-actions .primary").getBoundingClientRect().bottom <= frame.contentWindow.innerHeight,
            "Home primary action is below the first narrow viewport");
        doc.documentElement.style.fontSize = "200%";
        await new Promise(resolve => frame.contentWindow.requestAnimationFrame(() =>
            frame.contentWindow.requestAnimationFrame(resolve)));
        assert(doc.querySelector(".site-header").getBoundingClientRect().height < frame.contentWindow.innerHeight / 2,
            "Enlarged text consumes most of the viewport with navigation");
        for (const link of doc.querySelectorAll(".docs-versions a")) {
            const text = doc.createRange();
            text.selectNodeContents(link);
            assert(text.getClientRects().length === 1, "Version link text wraps at 200% scale");
        }
        doc = await load("troubleshooting.html?q=W1203");
        doc.documentElement.style.fontSize = "200%";
        await new Promise(resolve => frame.contentWindow.requestAnimationFrame(() =>
            frame.contentWindow.requestAnimationFrame(resolve)));
        assert(doc.getElementById("w1203").lastElementChild.getBoundingClientRect().width >= 100,
            "Enlarged issue title has no readable column");
        doc = await load("user_guide/output_files.html");
        frame.contentWindow.scrollTo(0, 2000);
        const outline = doc.getElementById("article-outline");
        assert(outline && outline.getBoundingClientRect().top >= -1 &&
            outline.getBoundingClientRect().bottom <= frame.contentWindow.innerHeight,
            "Article outline becomes inaccessible while reading");
        doc = await load("user_guide/fa_surface.html");
        const table = doc.querySelector(".table-scroll");
        assert(table && table.tabIndex === 0 && table.scrollWidth > table.clientWidth &&
            doc.documentElement.scrollWidth <= doc.documentElement.clientWidth,
            "Narrow scientific table is not independently scrollable");
        frame.setAttribute("sandbox", "allow-same-origin");
        const loaded = new Promise(resolve => frame.onload = resolve);
        frame.src = new URL("diagnostics.html", root).href;
        await loaded;
        doc = frame.contentDocument;
        for (const destination of ["diagnostics/best_track.html", "task_guides/best_track_comparison.html"]) {
            assert([...doc.querySelectorAll(`a[href="${destination}"]`)]
                .some(link => link.getClientRects().length), `Diagnostic link unavailable without JavaScript: ${destination}`);
        }
        const legacyLoaded = new Promise(resolve => frame.onload = resolve);
        frame.src = new URL("methods.html#polar-references", root).href;
        await legacyLoaded;
        doc = frame.contentDocument;
        assert(doc.querySelector('#polar-references a[href="atlas.html#polar-references"]')?.getClientRects().length,
            "Old polar reference has no relocation link without JavaScript");
    } finally {
        frame.remove();
    }
    return {referenceSite: "passed"};
})();
