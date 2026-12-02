import { replaceLocation } from "./common.js";
import { researchSummary, researchReferences } from "./research.js";

function showDiagnosticMethod() {
    const toggle = document.getElementById("best-track-toggle");
    const panel = document.getElementById("best-track");

    function setOpen(open) {
        if (open) panel.removeAttribute("hidden");
        else panel.setAttribute("hidden", "until-found");
        toggle.setAttribute("aria-expanded", String(open));
        toggle.textContent = open ? "Close method details" : "Explore the method →";
    }

    function openRequested() {
        const target = document.getElementById(location.hash.slice(1));
        if (target && panel.contains(target)) {
            setOpen(true);
            if (target === panel) document.getElementById("best-track-detail").focus();
            else target.scrollIntoView({block: "start"});
        } else if (!location.hash) {
            setOpen(false);
        }
    }

    toggle.addEventListener("click", () => {
        const open = panel.hasAttribute("hidden");
        setOpen(open);
        const url = new URL(location.href);
        if (open) url.hash = panel.id;
        else if (panel.contains(document.getElementById(url.hash.slice(1)))) url.hash = "";
        replaceLocation(url);
    });
    panel.addEventListener("beforematch", () => setOpen(true));
    window.addEventListener("hashchange", openRequested);
    openRequested();
}

document.getElementById("diagnostic-research-summary").append(researchSummary("best_track"));
document.getElementById("diagnostic-references").append(researchReferences("best_track"));
showDiagnosticMethod();
