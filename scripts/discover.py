#!/usr/bin/env python3
"""Discover candidate AI API sites from GitHub and Telegram.

Outputs research/candidates.json for human review; it never edits data.json.
"""

import argparse
import concurrent.futures
import datetime as dt
import html
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'research' / 'candidates.json'
CHANNELS = ROOT / 'sources' / 'telegram_channels.txt'
SEEDS = ROOT / 'sources' / 'seed_urls.txt'
SKIP_DOMAINS = {
    't.me', 'telegram.me', 'telegram.org', 'youtube.com', 'youtu.be',
    'github.com', 'raw.githubusercontent.com', 'twitter.com', 'x.com',
    'google.com', 'googleusercontent.com', 'cloudflare.com', 'linux.do',
    'nodeseek.com', 'hostloc.com', 'zhihu.com', 'bilibili.com',
    'avatars.githubusercontent.com', 'img.shields.io', 'shields.io',
    'star-history.com', 'install.sh', 'readme.md', 'contributing.md',
    'openai.com', 'anthropic.com', 'deepseek.com', 'qwen.ai', 'moonshot.cn',
    'groq.com', 'openrouter.ai', 'pollinations.ai', 'z.ai',
    'volces.com', 'fireworks.ai', 'vercel.sh', 'nvidia.com',
    'discord.gg', 'discord.com', 'rust-lang.org', 'fixupx.com', 'loc.cc',
    'yunamo.com', 'dangyun.com', 'apple.com', 'python.org', 'alipay.com',
    'nodeloc.com', 'localhost.cc', 'modelcontextprotocol.io',
    'migrate.sh', 'curl.sh', 'install.sh',
    'agentclientprotocol.com',
}
ALLOWED_TLDS = {
    'com','net','org','io','ai','cc','xyz','top','vip','me','app','dev','cn','co',
    'site','online','shop','fun','pro','link','club','tech','cloud','info','biz','ws',
    'tv','us','uk','de','jp','hk','tw','sg','ca','au','fr','nl','ru','in','id','my',
    'kr','ch','se','no','fi','dk','pl','it','es','br','mx','ar','za','tr','vn','th',
    'ph','kz','ua','by','am','ge','to','ac','gg','ly','sh','fm','la','im','is','so',
    'st','su','tk','ml','ga','cf','gq','work','live','life','world','space','website',
    'store','blog','news','page','run','build','tools','wiki','zone','network','systems',
    'services','agency','digital','media','studio','design','art','games','host','press',
    'email','group','team','solutions','software','codes','computer','technology','icu',
}
KEYWORDS = {
    '公益': 3, '免费': 2, '白嫖': 2, '签到': 2, '注册送': 2,
    '额度': 2, '中转': 2, 'API': 1, 'api': 1, 'new-api': 3,
    'OpenAI 兼容': 2, 'Anthropic 兼容': 2, 'Claude Code': 1, 'Codex': 1,
    '模型': 1, '网关': 1, '免费分组': 2, '体验额度': 1,
}


def fetch(url, timeout=15):
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) '
                      'AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1',
        'Accept': 'text/html,application/xhtml+xml,application/json',
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'ignore'), r.geturl(), r.status


def clean_url(raw):
    raw = html.unescape(raw.strip())
    raw = re.split(r'[`，。；、）】：]', raw)[0].rstrip('.,;:!?)]}')
    if raw.startswith('//'):
        raw = 'https:' + raw
    if not re.match(r'^https?://', raw, re.I):
        raw = 'https://' + raw
    try:
        p = urllib.parse.urlsplit(raw)
    except ValueError:
        return None
    host = p.netloc.lower().removeprefix('www.')
    if not host or ':' in host or any(ord(c) > 127 for c in host) or host in SKIP_DOMAINS:
        return None
    if host.rsplit('.', 1)[-1].lower() not in ALLOWED_TLDS:
        return None
    if any(host.endswith('.' + x) for x in SKIP_DOMAINS):
        return None
    if p.path.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg', '.mp4')):
        return None
    return urllib.parse.urlunsplit((p.scheme, p.netloc, p.path, p.query, ''))


def strip_html(text):
    text = re.sub(r'<br\s*/?>', '\n', text, flags=re.I)
    text = re.sub(r'<[^>]+>', '', text)
    return html.unescape(text).strip()


def score_text(text):
    score = 0
    reasons = []
    for word, weight in KEYWORDS.items():
        if word in text:
            score += weight
            reasons.append(word)
    return score, reasons


def add_candidate(candidates, url, score, reasons, source):
    url = clean_url(url)
    if not url:
        return
    domain = urllib.parse.urlsplit(url).netloc.lower().removeprefix('www.')
    item = candidates.setdefault(domain, {
        'domain': domain, 'url': url, 'score': 0, 'reasons': [], 'sources': [],
    })
    item['score'] = min(item['score'] + min(max(score, 0), 20), 100)
    item['reasons'] = sorted(set(item['reasons'] + reasons))
    item['sources'].append(source)


def github_repo_files(repo, token, max_files=4):
    headers = {'Accept': 'application/vnd.github.raw', 'User-Agent': 'freeai-hub-discovery'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    branch = repo.get('default_branch', 'main')
    files = ['README.md', 'data/sites.json', 'data/free-apis.json', 'sites.json']
    texts = []
    for name in files[:max_files]:
        url = f"https://raw.githubusercontent.com/{repo['full_name']}/{branch}/{name}"
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as r:
                texts.append(r.read().decode('utf-8', 'ignore'))
        except Exception:
            continue
    return '\n'.join(texts)


def github_candidates(repos, token, candidates, limit=30):
    for repo in repos[:limit]:
        text = github_repo_files(repo, token)
        if not text:
            continue
        score, reasons = score_text(text)
        for raw in re.findall(r'https?://[^\s<>"\'\])]+', text):
            add_candidate(candidates, raw, score, reasons, {
                'type': 'github', 'repo': repo['full_name'],
                'pushed_at': repo.get('pushed_at', ''), 'stars': repo.get('stars', 0),
            })
        for raw in re.findall(r'(?<![\w@])((?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,})', text):
            add_candidate(candidates, raw, score, reasons, {
                'type': 'github', 'repo': repo['full_name'],
                'pushed_at': repo.get('pushed_at', ''), 'stars': repo.get('stars', 0),
            })


def seed_repos():
    path = SEEDS
    if not path.exists():
        return []
    repos = []
    for line in path.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        m = re.match(r'https?://github\.com/([^/]+)/([^/]+)', line)
        if m and 'topics' not in m.group(1):
            repos.append({
                'full_name': f'{m.group(1)}/{m.group(2)}',
                'default_branch': 'main',
                'pushed_at': '', 'stars': 0,
            })
    return repos


def probe_candidate(item, timeout=10):
    p = urllib.parse.urlsplit(item['url'])
    base = f'{p.scheme}://{p.netloc}/'
    api_base = f'{p.scheme}://{p.netloc}/v1'
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    result = {'homeStatus': 0, 'title': '', 'homeScore': 0, 'apiBase': api_base, 'apiStatus': 0, 'apiLooksJson': False}
    for kind, url in [('home', base), ('api', api_base + '/models')]:
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': 'FreeAI-Hub-Discovery/1.0',
                'Accept': 'text/html,application/json',
            })
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                body = r.read(65536)
                if kind == 'home':
                    result['homeStatus'] = r.status
                    text = strip_html(body.decode('utf-8', 'ignore'))
                    result['homeScore'] = score_text(text)[0]
                    m = re.search(rb'<title[^>]*>(.*?)</title>', body, re.I | re.S)
                    if m:
                        result['title'] = html.unescape(m.group(1).decode('utf-8', 'ignore'))[:120]
                else:
                    result['apiStatus'] = r.status
                    result['apiLooksJson'] = b'"data"' in body[:20000] or b'"models"' in body[:20000]
        except urllib.error.HTTPError as e:
            result['homeStatus' if kind == 'home' else 'apiStatus'] = e.code
        except Exception:
            pass
    return result


def probe_candidates(candidates, limit=80):
    selected = [x for x in sorted(candidates, key=lambda x: x['score'], reverse=True) if x['score'] >= 2][:limit]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(probe_candidate, selected))
    for item, probed in zip(selected, results):
        item.update(probed)
        item['eligible'] = (
            (
                item.get('homeStatus') in (200, 301, 302)
                and item.get('homeScore', 0) >= 2
                and (
                    (item.get('apiStatus') == 200 and item.get('apiLooksJson'))
                    or item.get('apiStatus') in (401, 403)
                )
            )
            or (item.get('apiStatus') == 200 and item.get('apiLooksJson'))
        )



def telegram_messages(channel, days):
    url = f'https://t.me/s/{channel}'
    page, _, status = fetch(url)
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    blocks = re.split(r'<div class="tgme_widget_message(?: |")', page)
    messages = []
    for block in blocks[1:]:
        post = re.search(r'data-post="([^"]+)"', block)
        time_match = re.search(r'<time[^>]*datetime="([^"]+)"', block)
        text_match = re.search(
            r'<div class="tgme_widget_message_text[^>]*>(.*?)</div>', block, re.S)
        if not text_match:
            continue
        when = None
        if time_match:
            try:
                when = dt.datetime.fromisoformat(time_match.group(1).replace('Z', '+00:00'))
            except ValueError:
                pass
        if when and when < cutoff:
            continue
        text = strip_html(text_match.group(1))
        hrefs = re.findall(r'href="(https?://[^"]+)"', block, re.I)
        bare = re.findall(r'(?<![\w@])((?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,})(?:/[^\s<>"\']*)?', text)
        urls = []
        for value in hrefs + bare:
            cleaned = clean_url(value)
            if cleaned and cleaned not in urls:
                urls.append(cleaned)
        messages.append({
            'post': post.group(1) if post else '',
            'date': when.isoformat() if when else '',
            'text': text[:1000],
            'urls': urls,
        })
    return status, messages


def github_repos(days, token):
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    queries = [
        '公益站 AI API',
        '免费 API 公益站',
        'new-api 公益',
        'AI福利站',
        'free ai api',
        'free llm api',
    ]
    headers = {
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'freeai-hub-discovery',
    }
    if token:
        headers['Authorization'] = 'Bearer ' + token
    found = {}
    for query in queries:
        q = f'{query} pushed:>={since}'
        url = 'https://api.github.com/search/repositories?' + urllib.parse.urlencode({
            'q': q, 'sort': 'updated', 'order': 'desc', 'per_page': 10,
        })
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
        except Exception as e:
            print(f'github query failed: {query}: {e}', file=sys.stderr)
            continue
        for item in data.get('items', []):
            found[item['full_name']] = {
                'full_name': item['full_name'],
                'url': item['html_url'],
                'description': item.get('description') or '',
                'pushed_at': item.get('pushed_at') or '',
                'updated_at': item.get('updated_at') or '',
                'stars': item.get('stargazers_count', 0),
                'default_branch': item.get('default_branch', 'main'),
                'query': query,
            }
    return sorted(found.values(), key=lambda x: x['pushed_at'], reverse=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--days', type=int, default=7)
    parser.add_argument('--channels-file', default=str(CHANNELS))
    parser.add_argument('--output', default=str(OUT))
    parser.add_argument('--max-repos', type=int, default=30)
    parser.add_argument('--max-candidates', type=int, default=80)
    parser.add_argument('--no-probe', action='store_true')
    args = parser.parse_args()

    token = os.environ.get('GITHUB_TOKEN', '').strip()
    channels = []
    path = Path(args.channels_file)
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line and not line.startswith('#'):
                channels.append(line.removeprefix('https://t.me/').strip('/'))

    telegram = []
    candidates = {}
    for channel in channels:
        try:
            status, messages = telegram_messages(channel, args.days)
        except Exception as e:
            telegram.append({'channel': channel, 'status': 0, 'messages': 0, 'error': str(e)[:200]})
            continue
        telegram.append({'channel': channel, 'status': status, 'messages': len(messages)})
        for msg in messages:
            score, reasons = score_text(msg['text'])
            for url in msg['urls']:
                add_candidate(candidates, url, score, reasons, {
                    'type': 'telegram', 'channel': channel,
                    'date': msg['date'], 'post': msg['post'], 'text': msg['text'][:500],
                })

    repos = github_repos(args.days, token)
    seed_names = {x['full_name'] for x in repos}
    for repo in seed_repos():
        if repo['full_name'] not in seed_names:
            repos.append(repo)
            seed_names.add(repo['full_name'])
    github_candidates(repos, token, candidates, limit=args.max_repos)
    if not args.no_probe:
        probe_candidates(list(candidates.values()), limit=args.max_candidates)

    result = {
        'generatedAt': dt.datetime.now(dt.timezone.utc).isoformat(),
        'days': args.days,
        'channels': channels,
        'telegram': telegram,
        'githubRepos': repos,
        'seedRepos': seed_repos(),
        'eligibleCount': sum(1 for x in candidates.values() if x.get('eligible')),
        'candidates': sorted(candidates.values(), key=lambda x: (x.get('eligible', False), x['score']), reverse=True)[:100],
    }
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'wrote {out} · channels={len(channels)} · repos={len(repos)} · candidates={len(result["candidates"])}')


if __name__ == '__main__':
    main()
