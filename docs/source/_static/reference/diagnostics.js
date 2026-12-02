import { researchSummary, researchReferences } from "./research.js";

function showDiagnosticMethod() {
    const toggle = document.getElementById("best-track-toggle");
    const panel = document.getElementById("best-track");
    const heading = document.getElementById("best-track-detail");

    function setOpen(open) {
        if (open) panel.removeAttribute("hidden");
        else panel.setAttribute("hidden", "until-found");
        toggle.setAttribute("aria-expanded", String(open));
        toggle.textContent = open ? "Close method summary" : "Show method summary";
    }

    function openRequested() {
        const target = document.getElementById(location.hash.slice(1));
        if (target && panel.contains(target)) {
            setOpen(true);
            if (target === panel) heading.focus();
            else target.scrollIntoView({block: "start"});
        } else {
            setOpen(false);
        }
    }

    toggle.addEventListener("click", () => {
        const open = panel.hasAttribute("hidden");
        setOpen(open);
        const url = new URL(location.href);
        if (open) url.hash = panel.id;
        else if (panel.contains(document.getElementById(url.hash.slice(1)))) url.hash = "";
        if (url.href !== location.href) history.pushState(null, "", url);
        if (open) heading.focus();
    });
    panel.addEventListener("beforematch", () => setOpen(true));
    window.addEventListener("hashchange", openRequested);
    window.addEventListener("popstate", openRequested);
    toggle.hidden = false;
    openRequested();
    window.addEventListener("load", () => {
        if (location.hash === "#best-track" && document.activeElement === document.body) heading.focus();
    }, {once: true});
}

document.getElementById("diagnostic-research-summary").append(researchSummary("best_track"));
document.getElementById("diagnostic-references").append(researchReferences("best_track"));
showDiagnosticMethod();
