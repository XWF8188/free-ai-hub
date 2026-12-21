import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '_site'
FILES = ['index.html', 'app.js', 'styles.css', 'data.json']

owner = os.environ.get('GITHUB_OWNER', '').strip()
if not owner:
    raise SystemExit('GITHUB_OWNER is required')
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir()
for name in FILES:
    shutil.copy2(ROOT / name, OUT / name)

index = OUT / 'index.html'
html = index.read_text(encoding='utf-8').replace('__GITHUB_OWNER__', owner)
index.write_text(html, encoding='utf-8')
print(f'built {OUT} for owner={owner}')
