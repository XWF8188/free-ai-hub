import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '_site'
FILES = ['index.html', 'app.js', 'styles.css', 'data.json', 'CNAME']

owner = os.environ.get('GITHUB_OWNER', '').strip()
if not owner:
    raise SystemExit('GITHUB_OWNER is required')
version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir()
for name in FILES:
    shutil.copy2(ROOT / name, OUT / name)

index = OUT / 'index.html'
html = index.read_text(encoding='utf-8').replace('__GITHUB_OWNER__', owner).replace('__VERSION__', version)
index.write_text(html, encoding='utf-8')
print(f'built {OUT} for owner={owner}')
