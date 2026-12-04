"""Check the artifact intended for a public, fictional-only deployment."""
import json
from pathlib import Path
import subprocess
import sys
import shutil
import tempfile
import unittest
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parent


class FormDetector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms = []

    def handle_starttag(self, tag, attrs):
        if tag in ('form', 'input'):
            self.forms.append(tag)


class PublicDemoTest(unittest.TestCase):
    def test_build_contains_only_fictional_static_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            for name in ('build_demo.py', 'grader.py', 'server.py'):
                shutil.copyfile(ROOT / name, project / name)
            shutil.copytree(ROOT / 'web', project / 'web')
            subprocess.run([sys.executable, 'build_demo.py'], cwd=project, check=True, capture_output=True)
            output = project / 'public-demo'
            self.assertEqual({p.name for p in output.iterdir()}, {'index.html', 'style.css', 'app.js', 'sample.json'})
            html = (output / 'index.html').read_text(encoding='utf-8')
            page = FormDetector()
            page.feed(html)
            self.assertEqual(page.forms, [])
            self.assertIn('data-demo="sample"', html)
            report = json.loads((output / 'sample.json').read_text(encoding='utf-8'))
            self.assertEqual(report['url'], 'https://juniper.example/')
            self.assertTrue(report['findings'])


if __name__ == '__main__':
    unittest.main()
