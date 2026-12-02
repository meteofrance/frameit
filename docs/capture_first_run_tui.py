"""Regenerate the annotated first-run screenshots from the live terminal views.

conda activate frameit_env
python docs/capture_first_run_tui.py docs/source/_static/figures
"""

import asyncio
import re
import subprocess
import sys
from contextlib import chdir
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import yaml

from frameit.cli import _collect_report
from frameit.inspect_tui import InspectionApp
from frameit.testing.documentation_example import create_first_run_input
from frameit.validate_tui import ValidationApp

_SVG = "{http://www.w3.org/2000/svg}"
ET.register_namespace("", _SVG[1:-1])


def annotated(app, highlights):
    svg = app.export_screenshot(title=app.TITLE, simplify=True)
    # Keep the captures self-contained, without Rich's externally hosted font.
    svg = re.sub(r"@font-face\s*\{[^}]*\}", "", svg).replace("Fira Code, monospace", "monospace")
    root = ET.fromstring(svg, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    terminal = next(group for group in root.findall(f"{_SVG}g")
                    if "-clip-terminal" in group.get("clip-path", ""))
    matrix = terminal.find(f"{_SVG}g")
    labels = [(node, " ".join(node.text.split())) for node in matrix.findall(f"{_SVG}text")
              if node.text and node.text.strip() and node.text.strip() not in {"▌", "┃"}]
    overlay = ET.SubElement(root, f"{_SVG}g", {
        "transform": terminal.attrib["transform"], "stroke": "#F79335", "stroke-width": "3",
    })
    width, height = map(float, root.attrib["viewBox"].split()[2:])
    # Direct image links should open the native-size capture, even on narrow screens.
    root.set("width", f"{width:g}")
    root.set("height", f"{height:g}")
    for number, first, last in highlights:
        start = next(
            (float(node.attrib["y"]) for node, text in labels if text.startswith(first)), None)
        end = next(
            (float(node.attrib["y"]) for node, text in labels if text.startswith(last)), None)
        assert start is not None and end is not None and start <= end, (
            f"Highlight {number} labels not visible")
        rows = [node for node, _ in labels if start <= float(node.attrib["y"]) <= end]
        # Rich uses 20 px text; leave room for the glyphs and a badge beside them.
        left = min(float(node.attrib["x"]) for node in rows) - 4
        right = max(float(node.attrib["x"]) + float(node.attrib["textLength"]) for node in rows) + 4
        top = start - 18
        bottom = end + 5
        badge_x, badge_y = right + 18, top + 12
        assert badge_x + 14 < width - 10, f"Highlight {number} needs more terminal space"
        ET.SubElement(overlay, f"{_SVG}rect", {
            "x": f"{left:.1f}", "y": f"{top:.1f}", "width": f"{right-left:.1f}",
            "height": f"{bottom-top:.1f}", "rx": "5", "fill": "none",
        })
        ET.SubElement(overlay, f"{_SVG}circle", {
            "cx": f"{badge_x:.1f}", "cy": f"{badge_y:.1f}", "r": "14",
            "fill": "#F79335", "stroke": "none",
        })
        ET.SubElement(overlay, f"{_SVG}text", {
            "x": f"{badge_x:.1f}", "y": f"{badge_y+6:.1f}", "text-anchor": "middle",
            "fill": "#021633", "stroke": "none", "font-family": "sans-serif",
            "font-size": "18", "font-weight": "bold",
        }).text = str(number)
    ET.indent(overlay, space="    ")
    svg = ET.tostring(root, encoding="unicode")
    assert str(Path.cwd()) not in svg, "Capture contains local working directory"
    return "\n".join(line.rstrip() for line in svg.splitlines()) + "\n"


async def capture(config):
    inspection = InspectionApp(
        config, partial(_collect_report, config, command="inspect", sample_only=True))
    async with inspection.run_test(size=(84, 11)) as pilot:
        await inspection.workers.wait_for_complete()
        await pilot.press("2")
        await pilot.pause()
        assert inspection.result_code == 0
        fields = annotated(inspection, (
            (1, "Sample inspected", "atmosphere · AROME / NETCDF · 1 of 1 files inspected"),
            (2, "Variables", "Requested"),
        ))
        await pilot.resize_terminal(84, 20)
        await pilot.press("enter")
        await pilot.pause()
        field = annotated(inspection, (
            (3, "instructional_scalar", "Shape:"),
            (4, "YAML selector · instructional_scalar", "- instructional_scalar"),
        ))

    request = yaml.safe_load(config.read_text())
    request["run"]["name"] = "first-run"
    request["output"]["directory"] = "./results"
    config.write_text(yaml.safe_dump(request, sort_keys=False))
    validation = ValidationApp(config, partial(_collect_report, config, command="validate"))
    async with validation.run_test(size=(84, 23)) as pilot:
        await validation.workers.wait_for_complete()
        await pilot.press("1")
        await pilot.pause()
        assert validation.result_code == 0
        overview = annotated(validation, (
            (1, "Validation passed", "Metadata preflight"),
            (2, "Inputs 1 file scanned", "Outputs 1 planned"),
            (3, "RAM estimate", "Recommended allocation"),
        ))
        await pilot.resize_terminal(84, 16)
        await pilot.press("2", "enter")
        await pilot.pause()
        findings = annotated(validation, (
            (4, "During run · execution", "cleanup require execution."),
        ))
    return {
        "first-run-inspect-fields.svg": fields,
        "first-run-inspect-field.svg": field,
        "first-run-validate-overview.svg": overview,
        "first-run-validate-findings.svg": findings,
    }


if __name__ == "__main__":
    output = Path(sys.argv[1]).resolve()
    with TemporaryDirectory() as scratch, chdir(scratch):
        create_first_run_input(Path("data/first-run.nc"))
        subprocess.run([sys.executable, "-m", "frameit", "init", "arome-fixed-scalar"], check=True)
        screenshots = asyncio.run(capture(Path("frameit.yaml")))
    for name, svg in screenshots.items():
        (output / name).write_text(svg, encoding="utf-8")
