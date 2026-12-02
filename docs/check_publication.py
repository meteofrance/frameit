"""Check public documentation boundaries and assets using only the standard library."""

from __future__ import annotations

import argparse
import ast
import json
import math
import re
import runpy
import sys
import xml.etree.ElementTree as ET
import zlib
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN = re.compile(
    r"fa_epygram_c\d+|fa_(?:p\d+|c\d+|environment)\.ya?ml"
    r"|(?:docs/)?development/fa|fa_\w+_history(?:\.|/)"
    r"|Frozen\s+developer\s+evidence|\bFA\s+P\d+\b|\bEPyGrAM\s+C\d+\b"
    r"|\b(?:stage|increment)\s+[PC]\d+\b|upgrading_to_v2"
    r"|visualization_tools|frameit\.viz\b|conservative_experiment|wind_method_comparison"
    r"|batsirai|chido|belna|(?:all|3)CH09|1BT01|reference/illustrations|matrix_testing",
    re.IGNORECASE,
)
TEXT_SUFFIXES = {".html", ".js", ".txt", ".rst", ".yaml", ".yml", ".json"}
TROUBLESHOOTING_BOOKMARKS = (
    "configuration-fails-before-inputs-open",
    "input-or-metadata-validation-fails",
    "missing-mesonh-wind-projection",
    "meso-nh-wind-projection-parameters-are-missing",
    "no-common-times-or-a-shortened-track",
    "missing-polar-values-or-unexpected-vector-components",
    "memory-export-or-retry-problems",
)


def check_brand_assets(source: Path, artifact: Path | None = None) -> list[str]:
    """Check the configured marks, not the intentionally text-bearing master SVG."""
    settings = {
        node.targets[0].id: node.value.value
        for node in ast.parse((source / 'conf.py').read_text()).body
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant)
    }
    errors = []
    for name in ('html_logo', 'html_favicon'):
        value = settings.get(name)
        if (not isinstance(value, str) or not value or Path(value).is_absolute()
                or '..' in Path(value).parts or Path(value).suffix != '.svg'):
            errors.append(f'{name}: select a local relative SVG path')
            continue
        paths = [source / value]
        if artifact is not None:
            paths.append(artifact / '_static' / Path(value).name)
        for path in paths:
            try:
                root = ET.parse(path).getroot()
                box = [float(v) for v in root.get('viewBox', '').split()]
                if (root.tag != '{http://www.w3.org/2000/svg}svg' or len(box) != 4
                        or not all(math.isfinite(v) for v in box) or min(box[2:]) <= 0):
                    raise ValueError('expected SVG with a finite positive viewBox')
            except (OSError, ET.ParseError, ValueError) as exc:
                errors.append(f'{path}: invalid or missing SVG: {exc}')
                continue
            for node in root.iter():
                tag = node.tag.rsplit('}', 1)[-1]
                if tag in {'text', 'tspan', 'script', 'foreignObject', 'image'}:
                    errors.append(f'{path}: published mark contains live text/script/image: {tag}')
                if any(k.rsplit('}', 1)[-1].lower().startswith('on') for k in node.attrib):
                    errors.append(f'{path}: published mark contains a script event handler')
                if any(k.rsplit('}', 1)[-1] in {'href', 'src'} and not v.startswith('#')
                       for k, v in node.attrib.items()):
                    errors.append(f'{path}: published mark references an external resource')
                styles = node.get('style', '') + (node.text or '' if tag == 'style' else '')
                if ('font' in styles.lower() or 'url(' in styles.lower() or '@import' in styles.lower()
                        or any(k.startswith('font') for k in node.attrib)):
                    errors.append(f'{path}: published mark requires a font or CSS resource')
    return errors


def check_text(path: Path, text: str) -> list[str]:
    match = FORBIDDEN.search(text)
    if match is None:
        return []
    line = text.count("\n", 0, match.start()) + 1
    return [f"{path}:{line}: non-public reference {match.group()!r}"]


class _HTMLLinks(HTMLParser):
    def __init__(self, path: Path | None = None):
        super().__init__()
        self.anchors = Counter()
        self.links = []
        self.article_links = []
        self._main_tag = None
        self._main_depth = 0
        self._href = None
        self._label = []
        self._in_explorer_data = False
        self.explorer_data = []
        if path is not None:
            self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        if self._main_tag is None and (tag == "main" or ("role", "main") in attrs):
            self._main_tag = tag
        if tag == self._main_tag:
            self._main_depth += 1
        if tag == "a" and self._main_depth:
            self._href = dict(attrs).get("href")
            self._label.clear()
        if tag == "script" and dict(attrs).get("id") == "explorer-data":
            self._in_explorer_data = True
        for name, value in attrs:
            if value and (name == "id" or (tag == "a" and name == "name")):
                self.anchors[value] += 1
            if name in {"href", "src"} and value is not None:
                self.links.append((self.getpos()[0], name, value))

    def handle_data(self, data):
        if self._href is not None:
            self._label.append(data)
        if self._in_explorer_data:
            self.explorer_data.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_explorer_data = False
        if tag == "a" and self._href is not None:
            self.article_links.append((self._href, "".join(self._label).strip()))
            self._href = None
        if tag == self._main_tag:
            self._main_depth -= 1
            if not self._main_depth:
                self._main_tag = None


def _catalogue_links(data):
    """Links used by the interactive panels, including those not yet in the DOM."""
    for group in ("topics", "keys", "methods", "guides", "outputs"):
        for record in data.get(group, {}).values():
            for name in ("source", "reference", "guide"):
                if name in record:
                    yield record[name]
            if "next" in record:
                yield record["next"][1]
            if "figure" in record:
                yield "_static/figures/" + record["figure"][0]
            for identifier in record.get("keys", []):
                yield f"yaml.html#{identifier}"
            if group == "keys":
                for identifier in record.get("related", []):
                    yield f"yaml.html#{identifier}"
                for choice in record.get("choices", []):
                    if len(choice) == 3:
                        yield choice[2]
            if group == "topics" and "output" in record:
                yield f"outputs.html#{record['output']}"
            if group == "outputs":
                for _, href in record["related"]:
                    yield href


def check_local_links(artifact: Path, site_root: Path | None = None) -> list[str]:
    """Check HTML and generated reference links without network access."""
    artifact = artifact.resolve()
    root = site_root.resolve() if site_root is not None else artifact
    if not artifact.is_relative_to(root):
        return [f"{artifact}: artifact leaves site root {root}"]
    pages = {path.resolve(): _HTMLLinks(path) for path in sorted(root.rglob("*.html"))}
    errors = []

    def check_link(path, location, attribute, value, boundary):
        if not isinstance(value, str):
            errors.append(f"{location}: invalid URL {value!r}")
            return
        if not value and attribute == "src":
            errors.append(f"{location}: empty asset source")
            return
        try:
            url = urlsplit(value)
        except ValueError as exc:
            errors.append(f"{location}: invalid URL {value!r}: {exc}")
            return
        if url.scheme == "file":
            errors.append(f"{location}: nonportable file URL {value!r}")
            return
        if url.scheme or url.netloc:
            return
        decoded = unquote(url.path)
        if decoded.startswith("/"):
            errors.append(f"{location}: root-relative URL loses the site prefix {value!r}")
            return
        target = (path.parent / decoded).resolve() if decoded else path
        if not target.is_relative_to(boundary):
            errors.append(f"{location}: target leaves artifact {value!r}")
            return
        if target.is_dir():
            target /= "index.html"
        if not target.is_file():
            errors.append(f"{location}: missing local target {value!r}")
        elif url.fragment and target in pages and unquote(url.fragment) not in pages[target].anchors:
            errors.append(f"{location}: missing HTML anchor {value!r}")

    for path, page in pages.items():
        if not path.is_relative_to(artifact):
            continue
        for line, attribute, value in page.links:
            check_link(path, f"{path.relative_to(root)}:{line}", attribute, value, root)
        reference_site = (path.parent / "_static/reference/site.js").is_file()
        if page.explorer_data:
            location = f"{path.relative_to(root)}:explorer-data"
            try:
                data = json.loads("".join(page.explorer_data))
                for href in _catalogue_links(data):
                    check_link(path, location, "href", href, path.parent)
            except (ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
                errors.append(f"{location}: invalid reference catalogue: {exc}")
        elif reference_site and path.name in {
            "atlas.html", "yaml.html", "methods.html", "guides.html", "outputs.html",
            "diagnostics.html", "troubleshooting.html",
        }:
            errors.append(f"{path.relative_to(root)}: missing reference catalogue")
        if path.name != "atlas.html" or not (reference_site or page.explorer_data):
            continue
        # Every reference site has its own data, even under a version prefix.
        site = path.parent
        search = site / "_static/reference-search.json"
        issues = site / "_static/reference-issues.json"
        try:
            for entry in json.loads(search.read_text(encoding="utf-8")):
                check_link(site / "index.html", str(search.relative_to(root)), "href", entry["href"], site)
            for identifier, issue in json.loads(issues.read_text(encoding="utf-8")).items():
                location = f"{issues.relative_to(root)}:{identifier}"
                hub = site / "troubleshooting.html"
                for href in (issue["source"], issue["next"][1]):
                    check_link(hub, location, "href", href, site)
                for key in issue.get("keys", []):
                    check_link(hub, location, "href", f"yaml.html#{key}", site)
                body = _HTMLLinks()
                body.feed(issue["body"])
                for _, attribute, href in body.links:
                    check_link(hub, location, attribute, href, site)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
            errors.append(f"{site}: invalid or missing generated reference data: {exc}")
    return errors


def check_diagnostic_links(artifact: Path) -> list[str]:
    """Check code links against the source revision that built this HTML tree."""
    registry = ROOT / "src/frameit/utils/diagnostics.py"
    if not registry.is_file():
        return []
    codes = runpy.run_path(str(registry))["CODE_TOPICS"]
    guide = artifact / "troubleshooting"
    pages = {path.name: _HTMLLinks(path) for path in guide.glob("*.html")}
    index = pages.get("codes.html")
    links = {}
    for target, label in index.article_links if index else ():
        if match := re.match(r"([EW][0-9]{4})\b", label):
            links.setdefault(match[1], []).append(target)
    errors = []
    hub = artifact / "troubleshooting.html"
    bookmarks = _HTMLLinks(hub).anchors if hub.is_file() else {}
    for anchor in TROUBLESHOOTING_BOOKMARKS:
        if anchor not in bookmarks:
            errors.append(f"Missing troubleshooting bookmark: troubleshooting.html#{anchor}")
    for code, topic in codes.items():
        if not re.fullmatch(r"[EW][0-9]{4}", code):
            errors.append(f"Invalid FrameIt diagnostic ID: {code}")
        anchor = code.lower()
        page = f"{topic}.html"
        if [name for name, html in pages.items() for _ in range(html.anchors[anchor])] != [page]:
            errors.append(f"{code}: expected one anchor at troubleshooting/{page}#{anchor}")
        if links.get(code) != [f"{page}#{anchor}"]:
            errors.append(f"{code}: diagnostic index must link once to {page}#{anchor}")
    for name, page in pages.items():
        for anchor in page.anchors:
            if re.fullmatch(r"[ew][0-9]{4}", anchor) and anchor.upper() not in codes:
                errors.append(f"troubleshooting/{name}: unregistered diagnostic anchor {anchor}")
    issue_data = artifact / "_static/reference-issues.json"
    if issue_data.is_file():
        try:
            issues = json.loads(issue_data.read_text(encoding="utf-8"))
            generated = {identifier: (issue["code"], issue["source"]) for identifier, issue in issues.items()
                         if issue["kind"] != "symptom"}
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
            errors.append(f"{issue_data}: invalid troubleshooting data: {exc}")
        else:
            expected = {code.lower(): (code, f"troubleshooting/{topic}.html#{code.lower()}")
                        for code, topic in codes.items()}
            if generated != expected:
                errors.append(f"{issue_data}: generated diagnostic codes do not match the registry")
    return errors


def check_artifact(artifact: Path, site_root: Path | None = None) -> list[str]:
    errors = check_local_links(artifact, site_root)
    errors.extend(check_diagnostic_links(artifact))
    for name in ("index.html", "searchindex.js", "objects.inv", "_sources/index.rst.txt"):
        if not (artifact / name).is_file():
            errors.append(f"{artifact / name}: missing expected Sphinx product")
    for path in sorted(artifact.rglob("*")):
        if FORBIDDEN.search(path.relative_to(artifact).as_posix()):
            errors.append(f"{path}: non-public page copied into artifact")
        if path.is_file() and path.suffix in TEXT_SUFFIXES:
            errors.extend(check_text(path, path.read_text(encoding="utf-8")))
    inventory = artifact / "objects.inv"
    if inventory.is_file():
        try:
            header = inventory.read_bytes().split(b"\n", 4)
            if header[0] != b"# Sphinx inventory version 2":
                raise ValueError("expected Sphinx inventory version 2")
            text = zlib.decompress(header[4]).decode("utf-8")
        except (IndexError, ValueError, zlib.error) as exc:
            errors.append(f"{inventory}: invalid inventory: {exc}")
        else:
            errors.extend(check_text(inventory, text))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--site-root", type=Path,
                        help="Combined site root for cross-version local links")
    args = parser.parse_args()
    artifact = args.artifact
    if not artifact.is_dir():
        print(f"Not a documentation artifact directory: {artifact}")
        return 2
    errors = check_brand_assets(ROOT / 'docs/source', artifact)
    readme = ROOT / "README.md"
    errors.extend(check_text(readme, readme.read_text(encoding="utf-8")))
    for source in sorted((ROOT / "docs/source").rglob("*.rst")):
        errors.extend(check_text(source, source.read_text(encoding="utf-8")))
    errors.extend(check_artifact(artifact, args.site_root))
    if errors:
        print("\n".join(errors))
        return 1
    print("Public documentation boundary passed (sources, artifact, search, downloads, inventory, local links).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
