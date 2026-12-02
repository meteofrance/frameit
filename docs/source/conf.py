# Configuration file for the Sphinx documentation builder.

from __future__ import annotations

import os
import sys
from datetime import date
from importlib.metadata import version as get_version
from pathlib import Path


# Make the package importable for autodoc (src layout)
sys.path.insert(0, os.path.abspath("../../src"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "_ext"))


# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information
project = "FrameIt"
author = "Clément Soufflet, Maxence DEFERREZ"
copyright = f"{date.today().year}, {author}"
release = get_version("frameit")

language = "en"

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration
extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
    "sphinx.ext.mathjax",
    "reference_site",
]

autosummary_generate = True

templates_path = ["_templates"]
exclude_patterns = ["_build", "_ext", "_reference", "Thumbs.db", ".DS_Store"]


# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output


html_theme = "basic"
html_theme_options = {"nosidebar": True, "enable_search_shortcuts": False}
pygments_style = "default"
html_permalinks_icon = "#"
html_static_path = ["_static"]
html_logo = "_static/logo/frameit_logo.svg"
html_favicon = "_static/logo/frameit_logo_symbol_vector.svg"
html_css_files = ["custom.css"]
html_js_files = ["command-tabs.js", ("reference/site.js", {"type": "module"})]
html_title=f"FrameIt {release} documentation"

# Standalone local builds have no links to another documentation tree.
docs_channel = os.environ.get("FRAMEIT_DOCS_CHANNEL", "")
if docs_channel not in ("", "main", "develop"):
    raise ValueError("FRAMEIT_DOCS_CHANNEL must be main, develop, or empty")
html_context = {"docs_channel": docs_channel}
