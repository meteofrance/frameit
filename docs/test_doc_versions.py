"""Version navigation and publication readiness, exercised through real HTML."""

import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DOCS = Path(__file__).resolve().parent


class DocumentationVersionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.source = cls.root / 'docs/source'
        cls.source.mkdir(parents=True)
        package = cls.root / 'src/frameit'
        package.mkdir(parents=True)
        for name in ('__init__.py', '_version.py'):
            shutil.copyfile(DOCS.parent / 'src/frameit' / name, package / name)
        (cls.root / 'pyproject.toml').write_text('[project]\nname = "frameit"\nversion = "8.0.0rc1"\n')
        cls.installed = cls.root / 'installed'
        metadata = cls.installed / 'frameit-0.0.1.dist-info'
        metadata.mkdir(parents=True)
        (metadata / 'METADATA').write_text('Name: frameit\nVersion: 0.0.1\n')
        (cls.source / 'conf.py').write_text(
            (DOCS / 'source/conf.py').read_text() + '\nextensions = []\n')
        shutil.copytree(DOCS / 'source/_templates', cls.source / '_templates')
        shutil.copytree(DOCS / 'source/_static', cls.source / '_static')
        (cls.source / 'index.rst').write_text(
            'Documentation\n=============\n\n.. toctree::\n\n   guide/topic\n')
        (cls.source / 'guide').mkdir()
        (cls.source / 'guide/topic.rst').write_text('Topic\n=====\n')
        cls.site = cls.root / 'frameit'
        for channel, output in (
            ('main', cls.site), ('develop', cls.site / 'develop'),
            ('', cls.root / 'standalone'),
        ):
            result = cls.build(channel, output)
            if result.returncode:
                raise AssertionError(result.stdout + result.stderr)

    @classmethod
    def build(cls, channel, output):
        return subprocess.run(
            [sys.executable, '-m', 'sphinx', '-q', '-W', '-b', 'html',
             str(cls.source), str(output)],
            env=dict(os.environ, FRAMEIT_DOCS_CHANNEL=channel, PYTHONPATH=str(cls.installed)),
            capture_output=True, text=True,
        )

    def test_documentation_version_uses_checkout_not_stale_install(self):
        for output in (self.site, self.site / 'develop', self.root / 'standalone'):
            with self.subTest(output=output):
                html = (output / 'index.html').read_text()
                self.assertIn('FrameIt 8.0.0rc1 documentation</title>', html)
                self.assertIn('FrameIt 8.0.0rc1 documentation', html.split('<footer', 1)[1])

    def test_channel_navigation_in_real_html(self):
        from check_doc_versions import check_versions

        self.assertEqual(check_versions(self.site), [])
        for prefix in ('', 'develop/'):
            for page in ('index.html', 'guide/topic.html', 'search.html'):
                html = (self.site / prefix / page).read_text()
                self.assertIn('Stable (main)', html)
                self.assertIn('Development (develop)', html)
                self.assertEqual('docs-development-warning' in html, bool(prefix))
                if prefix:
                    self.assertIn('unreleased', html.lower())
                    self.assertLess(html.index('docs-development-warning'), html.index('<article'))

    def test_standalone_build_has_no_cross_version_links(self):
        html = (self.root / 'standalone/index.html').read_text()
        self.assertNotIn('data-docs-channel', html)
        self.assertNotIn('docs-development-warning', html)

    def test_invalid_channel_fails(self):
        result = self.build('typo', self.root / 'invalid')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('FRAMEIT_DOCS_CHANNEL', result.stdout + result.stderr)

    def test_incomplete_site_is_rejected(self):
        from check_doc_versions import check_versions

        self.assertTrue(check_versions(self.root / 'absent'))
        for filename in ('develop/index.html', 'objects.inv', 'develop/searchindex.js'):
            with self.subTest(filename=filename):
                path = self.site / filename
                original = path.read_bytes()
                path.unlink()
                try:
                    self.assertTrue(check_versions(self.site))
                finally:
                    path.write_bytes(original)

    def test_wrong_version_links_or_banner_are_rejected(self):
        from check_doc_versions import check_versions

        path = self.site / 'develop/guide/topic.html'
        original = path.read_text()
        for changed in (
            original.replace('../../index.html', '/index.html'),
            original.replace('../../index.html', 'https://example.org/index.html'),
            original.replace('../../index.html', '../../../index.html'),
            original.replace('docs-development-warning', 'missing-warning'),
            original.replace('Development documentation — unreleased.', 'Welcome.'),
            original.replace('aria-current="true"', 'aria-current="false"'),
            original.replace('data-docs-channel="main"', 'data-docs-channel="typo"'),
        ):
            with self.subTest(change=changed[:80]):
                self.assertNotEqual(changed, original)
                path.write_text(changed)
                try:
                    self.assertTrue(check_versions(self.site))
                finally:
                    path.write_text(original)

    def test_development_named_subdirectory_is_checked(self):
        from check_doc_versions import check_versions

        nested = self.site / 'develop/develop'
        nested.mkdir(exist_ok=True)
        page = nested / 'topic.html'
        page.write_text('<h1>Unversioned page</h1>')
        try:
            self.assertTrue(check_versions(self.site))
        finally:
            page.unlink()

    def test_malformed_link_is_reported_without_crashing(self):
        from check_doc_versions import check_versions

        page = self.site / 'develop/guide/topic.html'
        original = page.read_text()
        page.write_text(original.replace('../../index.html', 'https://[invalid'))
        try:
            self.assertTrue(check_versions(self.site))
        finally:
            page.write_text(original)

    def test_cli_rejects_incomplete_artifact(self):
        result = subprocess.run(
            [sys.executable, str(DOCS / 'check_doc_versions.py'), str(self.root / 'absent')],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)


class ReferenceSiteTests(unittest.TestCase):
    """Exercise the catalogue and the canonical articles in a real Sphinx build."""

    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.site = Path(temporary.name) / 'html'
        result = subprocess.run(
            [sys.executable, '-m', 'sphinx', '-q', '-W', '-b', 'html',
             str(DOCS / 'source'), str(cls.site)],
            env=dict(os.environ, FRAMEIT_DOCS_CHANNEL=''),
            capture_output=True, text=True,
        )
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)

    def test_reference_views_and_canonical_articles(self):
        from check_publication import _HTMLLinks

        for name in ('index', 'getting-started', 'guides', 'diagnostics',
                     'troubleshooting', 'atlas', 'yaml', 'methods', 'outputs',
                     'contents', 'getting_started/first_run'):
            with self.subTest(page=name):
                html = (self.site / f'{name}.html').read_text()
                self.assertIn('class="site-header"', html)
                self.assertIn('id="open-site-search"', html)
        self.assertIn('id="citation-bibtex"', (self.site / 'index.html').read_text())
        self.assertIn('multifield_vortex', _HTMLLinks(self.site / 'methods.html').anchors)
        self.assertIn('polar-policy', _HTMLLinks(self.site / 'yaml.html').anchors)
        self.assertIn('sources.&lt;id&gt;.model</a>', (self.site / 'yaml.html').read_text())
        self.assertIn('products/&lt;run&gt;.&lt;source&gt;.polar.nc', (self.site / 'outputs.html').read_text())
        article = (self.site / 'getting_started/first_run.html').read_text()
        self.assertIn('class="doc-article"', article)
        self.assertIn('role="main"', article)
        self.assertIn('id="read-the-configuration"', article)
        self.assertNotIn('id="explorer-data"', article)
        self.assertNotIn('reference-search.json"', article)
        search = (self.site / 'search.html').read_text()
        self.assertIn('name="legacy" value="1"', search)
        self.assertIn('id="fallback"', search)

    def test_issue_data_contains_every_registered_code(self):
        issues = json.loads((self.site / '_static/reference-issues.json').read_text())
        registry = runpy.run_path(
            str(DOCS.parent / 'src/frameit/utils/diagnostics.py'))['CODE_TOPICS']
        self.assertEqual(
            {identifier: (issue['code'], issue['source']) for identifier, issue in issues.items()
             if issue['kind'] != 'symptom'},
            {code.lower(): (code, f'troubleshooting/{topic}.html#{code.lower()}')
             for code, topic in registry.items()},
        )
        self.assertEqual(
            {identifier for identifier, issue in issues.items() if issue['kind'] == 'symptom'},
            {'results-that-look-wrong', 'no-product', 'missing-polar',
             'the-run-stopped-without-a-code', 'the-job-is-pending-or-the-run-is-quiet',
             'the-command-does-not-start', 'checks-are-deferred',
             'validation-is-taking-time-after-the-file-scan'},
        )
        self.assertIn('missing files', issues['e1201']['aliases'])
        self.assertIn('incomplete track', issues['w1502']['aliases'])
        self.assertIn('reference/inputs.html', issues['e1202']['body'])

    def test_search_preserves_exact_lookups_and_full_articles(self):
        entries = json.loads((self.site / '_static/reference-search.json').read_text())
        targets = {entry['href'] for entry in entries}
        self.assertIn('methods.html#multifield_vortex', targets)
        self.assertIn('troubleshooting.html#e1201', targets)
        self.assertTrue(any(entry['href'].startswith('outputs.html#polar--')
                            and 'support_fraction' in entry['title'] for entry in entries))
        self.assertTrue(any(entry['href'].startswith('getting_started/first_run.html#')
                            and 'instructional_scalar' in entry.get('terms', '')
                            for entry in entries))
        self.assertTrue(any(entry['href'].startswith('polar_projection/')
                            for entry in entries))

    def test_reference_site_links_resolve(self):
        from check_publication import check_local_links

        self.assertEqual(check_local_links(self.site), [])

    def test_incremental_build_refreshes_troubleshooting_and_search(self):
        from check_publication import _HTMLLinks

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source'
            source.mkdir()
            for name in ('_templates', '_static', '_reference', '_ext'):
                shutil.copytree(DOCS / 'source' / name, source / name)
            (source / 'conf.py').write_text(
                (DOCS / 'source/conf.py').read_text() + '\nextensions = ["reference_site"]\n')
            (source / 'index.rst').write_text(
                'Documentation\n=============\n\n.. toctree::\n\n   troubleshooting\n')
            (source / 'troubleshooting.rst').write_text(
                'Troubleshooting\n===============\n\n.. toctree::\n\n   troubleshooting/start\n')
            topic = source / 'troubleshooting/start.rst'
            topic.parent.mkdir()
            (topic.parent / 'diagram.svg').write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 10"><path d="M0 0h30v10z"/></svg>')
            (topic.parent / 'repair.txt').write_text('Instructional repair note')
            output = Path(directory) / 'html'
            for code, text in [('E0001', 'Original repair.'), ('E0002', 'Updated repair.')]:
                topic.write_text(
                    f'Start\n=====\n\n.. _{code.lower()}:\n\n{code}: Repair\n-------------\n\n{text}\n\n'
                    'See :download:`repair note <repair.txt>`.\n\n'
                    '.. image:: diagram.svg\n   :alt: Repair diagram\n   :width: 120px\n')
                result = subprocess.run(
                    [sys.executable, '-m', 'sphinx', '-q', '-W', '-b', 'html',
                     str(source), str(output)],
                    env=dict(os.environ, FRAMEIT_DOCS_CHANNEL=''),
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                issues = json.loads((output / '_static/reference-issues.json').read_text())
                self.assertEqual(list(issues), [code.lower()])
                self.assertIn(text, issues[code.lower()]['body'])
                body = _HTMLLinks()
                body.feed(issues[code.lower()]['body'])
                assets = [href for _, _, href in body.links]
                self.assertIn('_images/diagram.svg', assets)
                self.assertTrue(any(href.startswith('_downloads/') for href in assets))
                for href in assets:
                    self.assertTrue((output / href).is_file(), href)
                search = json.loads((output / '_static/reference-search.json').read_text())
                self.assertEqual([entry['exact'] for entry in search if entry['kind'] == 'Troubleshooting'],
                                 [code])
                hub = (output / 'troubleshooting.html').read_text()
                self.assertIn(f'id="{code.lower()}"', hub)
                if code == 'E0002':
                    self.assertNotIn('id="e0001"', hub)
            catalogue_path = source / '_reference/catalogue.json'
            catalogue = json.loads(catalogue_path.read_text())
            catalogue['topics']['inputs']['keys'].append('missing-key')
            catalogue_path.write_text(json.dumps(catalogue))
            result = subprocess.run(
                [sys.executable, '-m', 'sphinx', '-q', '-W', '-b', 'html',
                 str(source), str(output)],
                env=dict(os.environ, FRAMEIT_DOCS_CHANNEL=''),
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('missing-key', result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
