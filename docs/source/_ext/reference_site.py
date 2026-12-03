"""Build the interactive reference views from curated summaries and Sphinx documents."""

from __future__ import annotations

import json
import posixpath
import re
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from docutils import nodes
from jinja2.utils import htmlsafe_json_dumps
from sphinx.errors import SphinxError
from sphinx.util.osutil import relative_uri


NAVIGATION = [
    ("getting-started", "Getting started"), ("guides", "Task guides"),
    ("diagnostics", "Diagnostics"), ("troubleshooting", "Troubleshooting"),
    ("atlas", "Reference"),
]
VIEWS = {
    "index": ("FrameIt", None),
    "getting-started": ("Getting started", None),
    "guides": ("Task guides", "guides.js"),
    "diagnostics": ("Post-run diagnostics", "diagnostics.js"),
    "troubleshooting": ("Troubleshooting", "issues.js"),
    "atlas": ("Reference atlas", "reference.js"),
    "yaml": ("YAML keys", "reference.js"),
    "methods": ("Tracking methods", "methods.js"),
    "outputs": ("Outputs", "outputs.js"),
}
ISSUE_TOPICS = {
    "start": ("start", "Start & environment", ["Installation guide →", "getting_started/installation.html"]),
    "configuration": ("configuration", "Commands and YAML", ["Complete YAML reference →", "reference/all_keys.html"]),
    "inputs": ("inputs", "Input files and readers", ["Input formats →", "reference/inputs.html"]),
    "fields": ("fields", "Fields, levels and units", ["Field and level selection →", "reference/vertical_levels.html"]),
    "time": ("time", "Times and paired sources", ["Time support and association →", "concepts/time_support.html"]),
    "regions": ("centres", "Regions and tracks", ["Tracking methods →", "methods.html"]),
    "polar": ("polar", "Polar sampling", ["Polar sampling reference →", "polar_projection/xESMF_proj.html"]),
    "run": ("resources", "Running FrameIt", ["Resources and execution →", "getting_started/hpc.html"]),
    "outputs": ("outputs", "Output files, status and retries", ["Output explorer →", "outputs.html"]),
    "diagnostics": ("diagnostics", "Post-run diagnostics", ["Diagnostic prerequisites →", "diagnostics.html#best-track"]),
}
SYMPTOM_IDS = {
    "missing-values-in-a-polar-result": "missing-polar",
    "no-product-at-the-path-you-expected": "no-product",
    "checks-are-deferred-1": "checks-are-deferred",
}
CODE_HEADING = re.compile(r"^([EW]\d{4})\s*[:—–-]\s*")


def page_section(name):
    if name in ("getting-started", "what_is_frameit") or (
        name.startswith("getting_started/") and name != "getting_started/hpc"
    ):
        return "getting-started"
    if name == "guides" or name.startswith("task_guides/") or name == "getting_started/hpc":
        return "guides"
    for group in ("diagnostics", "troubleshooting"):
        if name == group or name.startswith(group + "/"):
            return group
    if name.startswith(("developper/", "contributing/")):
        return "developper/index"
    if name not in ("index", "contents", "search", "genindex"):
        return "atlas"
    return None


def compact(text):
    return " ".join(text.split())


def summary(text):
    return text if len(text) <= 175 else text[:172].rsplit(" ", 1)[0] + "…"


def validate_catalogue(catalogue):
    """Reject dangling identifiers before a view can be published."""
    def require(origin, group, identifiers):
        missing = set(identifiers) - catalogue[group].keys()
        if missing:
            raise SphinxError(f"{origin}: unknown {group} identifiers: {', '.join(sorted(missing))}")

    relations = {
        "topics": {"keys": "keys", "output": "outputs"},
        "keys": {"topic": "topics", "related": "keys", "output": "outputs"},
        "methods": {"keys": "keys", "inputTypes": "methodInputTypes"},
        "guides": {"keys": "keys", "area": "guideAreas"},
        "outputs": {"keys": "keys", "topic": "topics"},
        "issueHints": {"keys": "keys"},
    }
    for group, fields in relations.items():
        for identifier, record in catalogue[group].items():
            for field, target in fields.items():
                values = record.get(field, [])
                require(f"{group}.{identifier}.{field}", target,
                        [values] if isinstance(values, str) else values)
    for identifier, method in catalogue["methods"].items():
        if not method.get("inputTypes"):
            raise SphinxError(f"methods.{identifier}: missing input types")
    require("methods and method references", "researchGroups",
            [*catalogue["methods"], "polar", "grid", "best_track"])
    for identifier, group in catalogue["researchGroups"].items():
        require(f"researchGroups.{identifier}.papers", "researchPapers",
                [paper for paper, _ in group["papers"]])


def issue_body(builder, section, page):
    """Render the existing repair text with links relative to the hub page."""
    container = nodes.container()
    for child in section.children[1:]:
        if not isinstance(child, nodes.target):
            container += child.deepcopy()
    for reference in container.findall(nodes.reference):
        uri = reference.get("refuri")
        if uri is None and "refid" in reference:
            uri = "#" + reference.attributes.pop("refid")
        if uri is None:
            continue
        parts = urlsplit(uri)
        if parts.scheme or parts.netloc:
            continue
        path = posixpath.normpath(posixpath.join(posixpath.dirname(page), parts.path)) if parts.path else page
        if path.startswith("troubleshooting/") and re.fullmatch(r"[ew]\d{4}", parts.fragment):
            path = "troubleshooting.html"
        reference["refuri"] = urlunsplit(("", "", path, parts.query, parts.fragment))
    builder.post_process_images(container)
    return builder.render_partial(container)["fragment"]


def collect_issues(app, catalogue):
    issues = {}
    indexed_sections = set()
    env = app.env
    builder = app.builder
    hub = builder.get_target_uri("troubleshooting")
    builder.imgpath = relative_uri(hub, builder.imagedir)
    builder.dlpath = relative_uri(hub, "_downloads")
    for docname in sorted(env.found_docs):
        if not docname.startswith("troubleshooting/") or docname == "troubleshooting/codes":
            continue
        topic = docname.rsplit("/", 1)[1]
        area, _, default_next = ISSUE_TOPICS[topic]
        tree = env.get_doctree(docname)
        env.apply_post_transforms(tree, docname)
        page = builder.get_target_uri(docname)
        builder.current_docname = docname
        builder.secnumbers = env.toc_secnumbers.get(docname, {})
        builder.fignumbers = env.toc_fignumbers.get(docname, {})
        for section in tree.findall(nodes.section):
            if not isinstance(section.parent, nodes.section) or not isinstance(section.parent.parent, nodes.document):
                continue
            heading = section[0].astext()
            anchor = section["ids"][0]
            match = CODE_HEADING.match(heading)
            code = match[1] if match else "Symptom"
            kind = "error" if match and code.startswith("E") else "warning" if match else "symptom"
            identifier = code.lower() if match else SYMPTOM_IDS.get(anchor, anchor)
            if match and identifier not in section["ids"]:
                raise SphinxError(f"{docname}: missing explicit anchor for {code}")
            if identifier in issues:
                raise SphinxError(f"{docname}: duplicate troubleshooting entry {identifier}")
            text = compact(" ".join(child.astext() for child in section.children[1:]))
            hints = catalogue["issueHints"].get(identifier, {})
            issues[identifier] = {
                "code": code, "kind": kind, "area": area,
                "title": heading[match.end():] if match else heading,
                "summary": summary(text), "text": text,
                "body": issue_body(builder, section, page),
                "source": f"{page}#{identifier if match else anchor}",
                "keys": hints.get("keys", []), "next": hints.get("next", default_next),
                "aliases": hints.get("aliases", []),
            }
            indexed_sections.add((docname, anchor))
    order = {"error": 0, "warning": 1, "symptom": 2}
    return dict(sorted(issues.items(), key=lambda item: (
        order[item[1]["kind"]], item[1]["code"]
    ))), indexed_sections


def article_entries(app, indexed_sections):
    """Index each section's own text (including literal values), without nested copies."""
    for docname in sorted(app.env.found_docs - {"index"}):
        page_title = app.env.titles[docname].astext()
        page = app.builder.get_target_uri(docname)
        for section in app.env.get_doctree(docname).findall(nodes.section):
            anchor = section["ids"][0]
            if (docname, anchor) in indexed_sections:
                continue
            title = section[0].astext()
            text = compact(" ".join(child.astext() for child in section.children[1:]
                                    if not isinstance(child, nodes.section)))
            top_level = isinstance(section.parent, nodes.document)
            yield {
                "kind": "Documentation" if top_level else "Documentation section",
                "title": title, "detail": (summary(text) or title) if top_level else page_title,
                "terms": f"{page_title} {text}", "href": f"{page}#{anchor}",
            }


def prepare_article(app, doctree, docname):
    if app.builder.name == "html":
        for image in doctree.findall(nodes.image):
            image.setdefault("loading", "lazy")
        for table in list(doctree.findall(nodes.table)):
            wrapper = nodes.container(classes=["table-scroll"])
            table.parent.replace(table, wrapper)
            wrapper.append(table)


def search_entries(catalogue, issues, articles):
    yield from catalogue["landingEntries"]
    for identifier, topic in catalogue["topics"].items():
        yield dict(kind="Concept", title=topic["title"], detail=topic["description"],
                   terms=topic["note"], href=f"atlas.html?topic={identifier}#topic-panel")
    for identifier, key in catalogue["keys"].items():
        yield dict(kind="YAML key", title=key["path"], detail=f"{key['title']} — {key['description']}",
                   terms=" ".join([key["default"], key["type"], key["scope"], key["note"],
                                   key.get("keywords", ""), *(word for row in key["choices"] for word in row)]),
                   href=f"yaml.html#{identifier}")
    for identifier, method in catalogue["methods"].items():
        yield dict(kind="Method", title=method["title"], exact=method["selector"],
                   detail=f"{method['selector']} · {method['maturity']} — {method['summary']}",
                   terms=" ".join([method["inputs"], method["centre"], *method["formats"],
                                   *(word for row in method["details"] for word in row)]),
                   href=f"methods.html#{identifier}")
    for identifier, guide in catalogue["guides"].items():
        area = catalogue["guideAreas"][guide["area"]]
        yield dict(kind="Task", title=guide["title"], detail=f"{area} — {guide['description']}",
                   terms=" ".join([guide.get("command", ""), guide.get("keywords", ""),
                                   guide["note"], *guide["steps"]]),
                   href=f"guides.html#{identifier}")
    areas = {area: label for area, label, _ in ISSUE_TOPICS.values()}
    for identifier, issue in issues.items():
        yield dict(kind="Troubleshooting", title=f"{issue['code']} · {issue['title']}",
                   exact=issue["code"], detail=issue["summary"],
                   aliases=[f"{issue['kind']} {issue['code']}", *issue["aliases"],
                            *(catalogue["keys"][key]["path"] for key in issue["keys"])],
                   terms=" ".join([areas[issue["area"]], issue["text"], *issue["aliases"]]),
                   href=f"troubleshooting.html#{identifier}")
    for identifier, output in catalogue["outputs"].items():
        yield dict(kind="Output", title=output["file"], detail=f"{output['title']} — {output['description']}",
                   terms=f"{output['kind']} {output['format']} {output['note']}", href=f"outputs.html#{identifier}")
        for index, (name, dimensions, units, meaning, *expanded_aliases) in enumerate(output["fields"]):
            aliases = [*re.split(r"\s*[/,]\s*", name),
                       *(expanded_aliases[0] if expanded_aliases else [])]
            yield dict(kind="Output field", title=name, aliases=aliases,
                       detail=f"{output['title']} · {dimensions} · {units} — {meaning}",
                       terms=" ".join([output["file"], *aliases]), href=f"outputs.html#{identifier}--{index}")
    for citation, title, doi in catalogue["researchPapers"].values():
        yield dict(kind="Research reference", title=citation, detail=title, terms=doi, href=f"https://doi.org/{doi}")
    yield from catalogue["commands"]
    yield from articles


def fallback_links(name, catalogue, issues):
    if name == "troubleshooting":
        return [(identifier, f"{issue['code']} · {issue['title']}", issue["source"])
                for identifier, issue in issues.items()]
    if name == "outputs":
        links = []
        for identifier, output in catalogue["outputs"].items():
            links.append((identifier, output["file"], output["source"]))
            links.extend((f"{identifier}--{index}", f"{output['file']}: {field[0]}", output["source"])
                         for index, field in enumerate(output["fields"]))
        return links
    group = {"atlas": "topics", "yaml": "keys", "methods": "methods", "guides": "guides"}[name]
    return [(identifier if name != "atlas" else None, record.get("path", record["title"]),
             record.get("source", record.get("reference")))
            for identifier, record in catalogue[group].items()]


class ReferenceSite:
    """Build-local state, rebuilt from all documents even for incremental HTML builds."""

    def collect(self, app, env):
        if app.builder.name != "html":
            return []
        self.catalogue = json.loads((Path(app.srcdir) / "_reference/catalogue.json").read_text(encoding="utf-8"))
        validate_catalogue(self.catalogue)
        self.issues, indexed_sections = collect_issues(app, self.catalogue)
        self.search = list(search_entries(self.catalogue, self.issues, article_entries(app, indexed_sections)))
        # The hub depends on every troubleshooting article, not just its own RST.
        return ["troubleshooting"] if "troubleshooting" in env.found_docs else []

    def additional_pages(self, app):
        if app.builder.name != "html":
            return
        for name, (title, _) in VIEWS.items():
            if name not in ("index", "troubleshooting"):
                yield name, {"title": title}, f"reference/{name}.html"

    def page_context(self, app, name, template, context, doctree):
        if app.builder.name != "html":
            return None
        context.update(reference_site=True, site_navigation=NAVIGATION,
                       site_section=page_section(name))
        context["site_section_label"] = dict([*NAVIGATION, ("developper/index", "Development")]).get(
            context["site_section"]
        )
        if name not in VIEWS:
            return None
        title, script = VIEWS[name]
        context.update(reference_view=True, title=title)
        if script:
            app.add_js_file(f"reference/{script}", type="module")
        catalogue = self.catalogue
        data = {}
        if name in ("atlas", "yaml", "guides", "methods", "outputs", "troubleshooting"):
            context["fallback_links"] = fallback_links(name, catalogue, self.issues)
            data["keys"] = catalogue["keys"] if name == "yaml" else {
                identifier: {"path": key["path"], "title": key["title"]}
                for identifier, key in catalogue["keys"].items()
            }
        for group in {
            "atlas": ("topics",), "yaml": ("topics",), "guides": ("guides", "guideAreas"),
            "methods": ("methods", "methodInputTypes"),
            "diagnostics": ("researchPapers", "researchGroups"), "outputs": ("outputs",),
        }.get(name, ()):
            data[group] = catalogue[group]
        if name in ("atlas", "methods"):
            research_ids = ("polar", "grid") if name == "atlas" else catalogue["methods"]
            data["researchGroups"] = {
                identifier: catalogue["researchGroups"][identifier] for identifier in research_ids
            }
            data["researchPapers"] = {
                paper: catalogue["researchPapers"][paper]
                for group in data["researchGroups"].values() for paper, _ in group["papers"]
            }
        if name in ("atlas", "yaml"):
            data["outputLabels"] = {
                identifier: output["title"] for identifier, output in catalogue["outputs"].items()
            }
        if name == "troubleshooting":
            data["issueAreas"] = {area: label for area, label, _ in ISSUE_TOPICS.values()}
            context["issue_areas"] = data["issueAreas"]
            context["body"] = re.sub(r"<(/?)h([1-5])(?=[ >])",
                                     lambda match: f"<{match[1]}h{int(match[2]) + 1}", context["body"])
        if data:
            context["explorer_data_json"] = htmlsafe_json_dumps(
                data, ensure_ascii=False, sort_keys=False, separators=(",", ":")
            )
        return f"reference/{name}.html"

    def write_data(self, app, exception):
        if exception is not None or app.builder.name != "html":
            return
        static = Path(app.outdir) / "_static"
        for filename, data in (("reference-search.json", self.search), ("reference-issues.json", self.issues)):
            (static / filename).write_text(
                json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
            )


def setup(app):
    site = ReferenceSite()
    app.connect("env-updated", site.collect)
    app.connect("html-collect-pages", site.additional_pages)
    app.connect("html-page-context", site.page_context)
    app.connect("doctree-resolved", prepare_article)
    app.connect("build-finished", site.write_data)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
