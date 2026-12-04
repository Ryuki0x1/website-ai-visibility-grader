"""Build a static, fictional-only demo; no network fetching is included."""
from pathlib import Path
import json
import shutil

from grader import analyze
from server import SAMPLE_HTML, SAMPLE_ROBOTS

ROOT = Path(__file__).resolve().parent
DEST = ROOT / 'public-demo'
if DEST.is_symlink() or (DEST.exists() and any(p.name not in {'index.html', 'style.css', 'app.js', 'sample.json'} or not p.is_file() or p.is_symlink() for p in DEST.iterdir())):
    raise RuntimeError('public-demo contains unexpected files or links; inspect it before building')
DEST.mkdir(exist_ok=True)

html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
start, end = html.index('          <form id="audit-form">'), html.index('</form>', html.index('          <form id="audit-form">')) + len('</form>')
html = html[:start] + '          <p class="demo-note">This demo shows a fictional report. Live checks run locally.</p>' + html[end:]
html = html.replace('Check your website’s visibility.', 'Explore a sample report.')
html = html.replace('<body>', '<body data-demo="sample">').replace('href="/style.css"', 'href="./style.css"').replace('src="/app.js"', 'src="./app.js"').replace('href="/" aria-label="Site Lens home"', 'href="./" aria-label="Site Lens home"')
(DEST / 'index.html').write_text(html, encoding='utf-8')
for name in ('style.css', 'app.js'):
    shutil.copyfile(ROOT / 'web' / name, DEST / name)
sample = analyze(SAMPLE_HTML, 'https://juniper.example/', robots=SAMPLE_ROBOTS)
(DEST / 'sample.json').write_text(json.dumps(sample, ensure_ascii=False), encoding='utf-8')
print(f'Fictional-only static demo built at {DEST}')
