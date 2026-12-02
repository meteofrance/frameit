"""Compact regression cases for the public documentation boundary."""

import json
import tempfile
import textwrap
import unittest
import zlib
import importlib.util
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from check_publication import check_artifact, check_text


class PublicationBoundaryTests(unittest.TestCase):
    def test_artifact_rejects_duplicate_codes_and_missing_old_hub_fragment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            guide = root / "troubleshooting"
            guide.mkdir()
            (guide / "start.html").write_text('<h2 id="e0999">E0999</h2>' * 2)
            (guide / "codes.html").write_text('<main><a href="start.html#e0999">E0999</a></main>')
            (root / "troubleshooting.html").write_text("<h1>Troubleshooting</h1>")
            errors = check_artifact(root)
            self.assertTrue(any("E0999" in error and "one anchor" in error for error in errors))
            self.assertTrue(any("missing-mesonh-wind-projection" in error for error in errors))

    def test_diagnostic_index_rejects_a_link_to_the_wrong_article(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            guide = root / 'troubleshooting'
            guide.mkdir()
            (guide / 'start.html').write_text('<h2 id="e0999">E0999</h2>')
            (guide / 'other.html').write_text('<h2 id="different">Another entry</h2>')
            (guide / 'codes.html').write_text(
                '<main><a href="other.html#different">E0999</a></main>')
            self.assertTrue(any('E0999' in error and 'index' in error
                                for error in check_artifact(root)))

    def test_diagnostic_link_check_rejects_an_unregistered_code(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            guide = root / "troubleshooting"
            guide.mkdir()
            (guide / "start.html").write_text('<h2 id="w9999">W9999</h2>')
            (guide / "codes.html").write_text('<a href="start.html#w9999">W9999</a>')
            self.assertIn("troubleshooting/start.html: unregistered diagnostic anchor w9999",
                          check_artifact(root))

    def test_diagnostic_index_rejects_swapped_repairs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            guide = root / "troubleshooting"
            guide.mkdir()
            (guide / "start.html").write_text('<h2 id="e0001">E0001: Wrong option</h2>')
            (guide / "run.html").write_text('<h2 id="e0002">E0002: Interrupted</h2>')
            (guide / "codes.html").write_text(
                '<nav><a href="start.html#e0001">E0001: Wrong option</a></nav>'
                '<div role="main"><div>'
                '<a href="run.html#e0002"><span>E0001: Wrong option</span></a>'
                '<a href="start.html#e0001"><span>E0002: Interrupted</span></a>'
                '</div></div>'
            )
            errors = check_artifact(root)
            for code in ("E0001", "E0002"):
                self.assertTrue(any(code in error and "index" in error for error in errors))

    def test_code_index_checks_article_links_not_sidebar_headings(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            guide = root / "troubleshooting"
            guide.mkdir()
            (guide / "start.html").write_text(
                '<section id="e0999-unexpected"><h2 id="e0999">E0999: Unexpected</h2></section>')
            (guide / "codes.html").write_text(
                '<nav><a href="start.html#e0999-unexpected">E0999: Unexpected</a></nav>'
                '<main><p><a href="start.html#e0999"><span>E0999: Unexpected</span></a></p></main>'
            )
            self.assertFalse(any("E0999" in error for error in check_artifact(root)))

    def test_combined_site_links_are_bounded(self):
        from check_publication import check_local_links

        with tempfile.TemporaryDirectory() as directory:
            site = Path(directory) / 'site'
            development = site / 'develop'
            development.mkdir(parents=True)
            (site / 'index.html').write_text('<h1 id="home">Stable</h1>')
            page = development / 'index.html'
            page.write_text('<a href="../index.html#home">Stable</a>')
            self.assertEqual(check_local_links(development, site_root=site), [])
            self.assertTrue(check_local_links(development))
            for target in ('../../secret.html', '../missing.html', '../index.html#absent'):
                with self.subTest(target=target):
                    page.write_text(f'<a href="{target}">Bad</a>')
                    self.assertTrue(check_local_links(development, site_root=site))
            self.assertTrue(check_local_links(site, site_root=development))

    def test_public_readme_is_checked_alongside_sphinx_sources(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        import check_publication as checker

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "docs/source"
            source.mkdir(parents=True)
            (source / "conf.py").write_text("")
            (root / "README.md").write_text("Run chido.yaml")
            artifact = root / "html"
            artifact.mkdir()
            output = StringIO()
            with patch.object(checker, "ROOT", root), patch.object(
                checker.sys, "argv", ["check_publication.py", str(artifact)]
            ), redirect_stdout(output):
                checker.main()
            self.assertIn("README.md:1: non-public reference", output.getvalue())

    def test_real_event_references_are_not_public_documentation(self):
        for text in ("BATSIRAI", "chido", "BELNA", "1BT01.1.MXX30.001dg.nc",
                     "reference/illustrations.html", "matrix_testing.html"):
            with self.subTest(text=text):
                self.assertTrue(check_text(Path("topic.html"), text))

    def test_real_event_assets_are_rejected_even_without_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / "_static/batsirai-private.png"
            image.parent.mkdir()
            image.write_bytes(b"not publicly distributable")
            self.assertTrue(any("batsirai-private.png" in error and "non-public" in error
                                for error in check_artifact(root)))

    def test_utrack_configuration_example_is_valid_yaml(self):
        import yaml

        path = Path(__file__).parent / 'source/tracker/utrack.rst'
        block = path.read_text().split('.. code-block:: yaml\n\n', 1)[1].split('\n\n', 1)[0]
        example = yaml.safe_load(textwrap.dedent(block))
        self.assertEqual(example['region']['tracker'], {
            'method': 'utrack', 'weights_file': './model_latest.ckpt',
            'use_gpu': False, 'batch_size': 16})

    def test_experimental_comparisons_are_development_only(self):
        for name in ('conservative_experiment', 'wind_method_comparison'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / f'{name}.html').write_text('<h1>Internal numerical experiment</h1>')
                self.assertTrue(any('non-public page copied' in error
                                    for error in check_artifact(root)))

    def test_all_keys_reference_covers_the_current_schema(self):
        import yaml
        from frameit.core.configuration import DEFAULTS, resolve_schema

        path = Path(__file__).parent / 'source/_static/configuration-reference.yaml'
        reference = yaml.safe_load(path.read_text())

        def paths(mapping, prefix=''):
            result = set()
            for key, value in mapping.items():
                name = f'{prefix}.{key}' if prefix else key
                result.add(name)
                if isinstance(value, dict):
                    result |= paths(value, name)
            return result

        self.assertEqual(set(reference), set(DEFAULTS))
        self.assertFalse(paths(DEFAULTS) - paths(reference))
        self.assertEqual(reference['schema_version'], 3)
        self.assertIn('atmosphere', reference['sources'])
        source = reference['sources']['atmosphere']
        self.assertIn('2d', source['variables'])
        self.assertIn('3d', source['variables'])
        self.assertIn('sample_field', source['field_metadata'])
        self.assertIn('sample_cube', source['native_cubes'])
        _, requests, polar = resolve_schema(reference, base_dir=path.parent)
        self.assertEqual(requests['atmosphere']['exports']['model_grid'],
                         ['sample_field', 'sample_cube'])
        self.assertEqual(polar['atmosphere'], ['sample_field', 'sample_cube'])

    def test_local_links_resolve_relative_encoded_downloads_and_fragments(self):
        from check_publication import check_local_links

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'guide').mkdir()
            (root / 'downloads').mkdir()
            (root / 'downloads/data #1.nc').write_bytes(b'instructional download')
            (root / 'symbol.svg').write_text('<svg/>')
            (root / 'index.html').write_text('''
                <h1 id="top">Native SFX.TG1P1; C0/C1; schema 2.</h1>
                <a href="guide/?highlight=units#native%20levels">Guide</a>
                <a href="downloads/data%20%231.nc" download>Download</a>
                <img src="symbol.svg"><a href="#top">Top</a>
                <a href="https://example.org/unavailable#id">External</a>
                <a href="//example.org/topic">Remote</a>
                <a href="mailto:author@example.org">Author</a>
            ''')
            (root / 'guide/index.html').write_text('''
                <h1 id="native levels">Levels</h1>
                <a href="../index.html#top">Start</a><a href="?q=native">Search</a>
            ''')
            self.assertEqual(check_local_links(root), [])
            for target in ('downloads/data #1.nc', 'symbol.svg', 'guide/index.html'):
                with self.subTest(target=target):
                    path = root / target
                    content = path.read_bytes()
                    path.unlink()
                    self.assertTrue(check_local_links(root))
                    path.write_bytes(content)
            (root / 'guide/index.html').write_text('<h1 id="different">Levels</h1>')
            self.assertTrue(check_local_links(root))

    def test_local_links_reject_missing_assets_anchors_and_nonportable_paths(self):
        from check_publication import check_local_links

        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            root = parent / 'html'
            root.mkdir()
            (parent / 'private.txt').write_text('not a published artifact')
            for link in ('<a href="missing.html">Missing</a>',
                         '<a href="#absent">Absent anchor</a>',
                         '<img src="missing.svg">', '<script src="missing.js"></script>',
                         '<link href="missing.css" rel="stylesheet">', '<img src="">',
                         '<a href="../private.txt">Outside</a>',
                         '<a href="file:///private.txt">Local machine</a>',
                         '<a href="http://[invalid">Malformed URL</a>'):
                with self.subTest(link=link):
                    (root / 'index.html').write_text(link)
                    self.assertTrue(check_local_links(root))

    def test_root_relative_links_are_not_portable_under_a_site_prefix(self):
        from check_publication import check_local_links

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'symbol.svg').write_text('<svg/>')
            (root / 'topic.html').write_text('<h1 id="ok">Topic</h1>')
            (root / 'theme.css').write_text('body { color: navy }')
            for link in ('<img src="/symbol.svg">',
                         '<a href="/topic.html#ok">Topic</a>',
                         '<link href="/%74heme.css" rel="stylesheet">'):
                with self.subTest(link=link):
                    (root / 'index.html').write_text(link)
                self.assertTrue(check_local_links(root))

    def test_generated_reference_links_are_checked(self):
        from check_publication import check_local_links

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            static = root / '_static'
            static.mkdir()
            (static / 'reference').mkdir()
            (static / 'reference/site.js').write_text('')
            (root / 'index.html').write_text('<h1 id="home">FrameIt</h1>')
            (root / 'atlas.html').write_text(
                '<script type="application/json" id="explorer-data">'
                '{"topics":{"one":{"reference":"index.html#home"}}}</script>')
            (root / 'troubleshooting.html').write_text(
                '<h1 id="e0001">Repair</h1>'
                '<script type="application/json" id="explorer-data">{"keys":{}}</script>')
            search = static / 'reference-search.json'
            issues = static / 'reference-issues.json'
            search.write_text(json.dumps([{'href': 'index.html#home'}]))
            issues.write_text(json.dumps({'e0001': {
                'source': 'index.html#home', 'next': ['Home', 'index.html'],
                'body': '<p><a href="index.html#home">Home</a></p>',
            }}))
            self.assertEqual(check_local_links(root), [])
            for path, bad in (
                (search, '[{"href":"index.html#missing"}]'),
                (issues, '{"e0001":{"source":"index.html","next":["Home","index.html"],'
                         '"body":"<a href=\\"missing.html\\">Bad</a>"}}'),
                (root / 'atlas.html', '<script type="application/json" id="explorer-data">'
                 '{"topics":{"one":{"reference":"missing.html"}}}</script>'),
                (root / 'atlas.html', '<script type="application/json" id="explorer-data">'
                 '{"topics":{"one":{"keys":["missing-key"]}}}</script>'),
            ):
                with self.subTest(path=path):
                    original = path.read_text()
                    path.write_text(bad)
                    self.assertTrue(check_local_links(root))
                    path.write_text(original)
            search.unlink()
            self.assertTrue(check_local_links(root))
            (root / 'atlas.html').write_text('<h1>Atlas</h1>')
            self.assertTrue(check_local_links(root))

    def test_first_run_and_quick_start_have_different_roles(self):
        source = Path(__file__).parent / 'source/getting_started'
        self.assertTrue((source / 'first_run.rst').is_file())
        first = (source / 'first_run.rst').read_text()
        quick = (source / 'quick_start.rst').read_text()
        self.assertTrue(first.startswith('Your first run\n'))
        self.assertTrue(quick.startswith('Quick start\n'))
        self.assertIn('testing.documentation_example', first)
        self.assertIn('run.name', first)
        self.assertIn('output.directory', first)
        self.assertIn('literalinclude:: ../../../src/frameit/templates/arome-fixed-scalar.yaml', first)
        self.assertNotIn('testing.documentation_example', quick)
        self.assertIn('frameit init mesonh --tracking fixed_box --output region.yaml', quick)
        self.assertIn('frameit run region.yaml', quick)

    def test_schema_upgrade_page_is_not_public_content(self):
        self.assertTrue(check_text(Path('topic.rst'),
                                  'See getting_started/upgrading_to_v2.html'))

    def test_plotting_references_fail_publication(self):
        for text in ('See visualization_tools/rotate_polar_axes.html',
                     'from frameit.viz import setup_geodesic_polar_ax'):
            with self.subTest(text=text):
                self.assertTrue(check_text(Path('topic.rst'), text))

    def test_brand_assets_require_local_valid_font_independent_svg(self):
        from check_publication import check_brand_assets

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            (source / 'conf.py').write_text(
                "html_logo = '_static/logo/wordmark.svg'\n"
                "html_favicon = '_static/logo/symbol.svg'\n")
            self.assertEqual(len(check_brand_assets(source)), 2)
            folder = source / '_static/logo'
            folder.mkdir(parents=True)
            good = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 10"><path d="M0 0h10v10z"/></svg>'
            (folder / 'wordmark.svg').write_text(good)
            (folder / 'symbol.svg').write_text(good)
            self.assertEqual(check_brand_assets(source), [])
            for bad in ('<svg', good.replace('<path', '<text>FrameIt</text><path'),
                        good.replace('<path', '<script>alert(1)</script><path'),
                        good.replace('<path', '<path onload="alert(1)"'),
                        good.replace('<path', '<use href="https://example.org/logo.svg"/><path'),
                        good.replace('<path', '<style>@font-face {src:url(font.woff)}</style><path'),
                        good.replace('30 10', '0 10')):
                with self.subTest(bad=bad):
                    (folder / 'wordmark.svg').write_text(bad)
                    self.assertTrue(check_brand_assets(source))
            (folder / 'wordmark.svg').write_text(good)
            artifact = source / 'html'
            self.assertTrue(check_brand_assets(source, artifact))
            (artifact / '_static').mkdir(parents=True)
            for name in ('wordmark.svg', 'symbol.svg'):
                (artifact / '_static' / name).write_text(good)
            self.assertEqual(check_brand_assets(source, artifact), [])

    @unittest.skipUnless(importlib.util.find_spec('fontTools') and shutil.which('fc-match'),
                         'Logo regeneration needs optional FontTools and the exact local typeface')
    def test_outlined_wordmark_preserves_composition_and_source(self):
        root = Path(__file__).resolve().parent
        master = root / 'source/_static/logo/frameit_logo_vector.svg'
        family, font = subprocess.check_output([
            'fc-match', '-f', '%{family}\n%{file}', 'simpletix'], text=True).splitlines()
        if family != 'simpletix':
            self.skipTest('Logo regeneration needs the exact Simpletix face')
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / 'outlined.svg'
            before = master.read_bytes()
            result = subprocess.run([sys.executable, str(root / 'outline_logo.py'),
                                     '--font', font, '--output', str(destination)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(master.read_bytes(), before)
            for line in destination.read_text().splitlines():
                self.assertEqual(line, line.rstrip())
            svg = ET.parse(destination).getroot()
            self.assertEqual(svg.get('viewBox'), '0 0 2172 724')
            self.assertEqual((svg.get('width'), svg.get('height')), ('2172', '724'))
            self.assertFalse(svg.findall('.//{http://www.w3.org/2000/svg}text'))
            wordmark = svg.find("{http://www.w3.org/2000/svg}g[@id='outlined-wordmark']")
            self.assertIsNotNone(wordmark)
            self.assertEqual(len(wordmark), 7)
            self.assertEqual([p.get('fill').lower() for p in wordmark],
                             ['#00978f'] + ['#021633']*4 + ['#ec7600']*2)
            self.assertTrue(all('rotate(' not in p.get('transform') for p in wordmark))

    def test_native_identities_and_scientific_terms_are_not_roadmap_labels(self):
        self.assertEqual(check_text(Path("topic.rst"),
            "Native C0/C1, quintic C2 smoothness, SFX.TG1P1 and SFX.WG1P1; schema 2."), [])
        for text in ("see FA P4 spectral notes", "EPyGrAM C1 qualification",
                     ".. literalinclude:: ../../../src/frameit/testing/catalogs/fa_c1.yaml",
                     ".. include:: ../../development/fa/fa_contracts_history.rst"):
            with self.subTest(text=text):
                self.assertTrue(check_text(Path("topic.rst"), text))

    def test_stale_or_hidden_records_and_inventory_entries_fail(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory, patch(
            "check_publication.check_diagnostic_links", return_value=[]
        ):
            root = Path(directory)
            (root / "_sources").mkdir()
            (root / "_sources/index.rst.txt").write_text("Current user topics\n")
            (root / "index.html").write_text("<h1>Current user topics</h1>")
            (root / "searchindex.js").write_text("Search.setIndex({})")
            header = b"# Sphinx inventory version 2\n# Project: FrameIt\n# Version: 1.1.0\n# zlib\n"
            (root / "objects.inv").write_bytes(
                header + zlib.compress(b"index std:doc 1 index.html -\n"))
            self.assertEqual(check_artifact(root), [])
            (root / 'index.html').write_text('<a href="missing.html">Broken</a>')
            self.assertTrue(check_artifact(root))
            (root / 'index.html').write_text('<h1>Current user topics</h1>')
            for name, content in (("fa_epygram_c1.html", "A hidden orphan page"),
                                  ("visualization_tools.html", "A stale plotting page"),
                                  ("_sources/copied.rst.txt", "Frozen developer evidence"),
                                  ("searchindex.js", "user_guide/fa_epygram_c4")):
                with self.subTest(name=name):
                    path = root / name
                    previous = path.read_bytes() if path.exists() else None
                    path.write_text(content)
                    self.assertTrue(check_artifact(root))
                    if previous is None:
                        path.unlink()
                    else:
                        path.write_bytes(previous)
            (root / "objects.inv").write_bytes(header + zlib.compress(
                b"user_guide/fa_epygram_c3 std:doc 1 user_guide/fa_epygram_c3.html -\n"))
            self.assertTrue(check_artifact(root))


if __name__ == "__main__":
    unittest.main()
