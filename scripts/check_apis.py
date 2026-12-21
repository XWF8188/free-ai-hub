import json
import ssl
import urllib.request
import urllib.error
import concurrent.futures
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data.json'
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

def endpoint(site):
    base = (site.get('apiBase') or '').rstrip('/')
    if not base:
        return None
    if 'aihorde.net' in base:
        return base + '/status/models'
    return base + '/models'

def probe(site):
    url = endpoint(site)
    if not url:
        return site['id'], 0, '未标注 API 地址'
    req = urllib.request.Request(url, headers={
        'User-Agent': 'FreeAI-Hub-API-Checker/1.0',
        'Accept': 'application/json',
    })
    try:
        with urllib.request.urlopen(req, timeout=12, context=CTX) as r:
            return site['id'], r.status, r.geturl()
    except urllib.error.HTTPError as e:
        return site['id'], e.code, e.geturl()
    except Exception as e:
        return site['id'], 0, type(e).__name__

def note(status):
    if status == 200:
        return '接口可访问'
    if status in (401, 403):
        return '接口存在，需要 API Key'
    if status == 404:
        return '模型列表路径未确认'
    if status == 0:
        return '当前无法连接'
    return f'HTTP {status}'

data = json.loads(DATA.read_text(encoding='utf-8'))
sites = data.get('sites', [])
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
    results = {sid: (status, url) for sid, status, url in pool.map(probe, sites)}

today = date.today().isoformat()
for site in sites:
    status, _ = results.get(site['id'], (0, ''))
    site['apiStatus'] = status
    site['apiNote'] = note(status)
    site['apiChecked'] = today
data['snapshotAt'] = today
DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

reachable = sum(1 for s in sites if s.get('apiStatus') in (200, 401, 403))
print(f'checked {len(sites)} sites, reachable API {reachable}, date {today}')
