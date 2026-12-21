#!/usr/bin/env python3
"""Bump VERSION, commit, tag and create a GitHub Release.

Usage:
  python3 scripts/release.py patch --notes "新增 N 个站点"
  python3 scripts/release.py minor --notes-file notes.md
  python3 scripts/release.py --current --notes "首个公开版本"
"""

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION_FILE = ROOT / 'VERSION'
CHANGELOG = ROOT / 'CHANGELOG.md'


def run(cmd, env=None, check=True, capture=False):
    proc = subprocess.run(
        cmd,
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=capture,
        check=False,
    )
    if check and proc.returncode:
        msg = (proc.stderr or proc.stdout or '').strip()
        raise SystemExit(f"command failed: {' '.join(cmd)}\n{msg}")
    return proc


def read_version():
    value = VERSION_FILE.read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+', value):
        raise SystemExit(f'VERSION is not semver: {value!r}')
    return value


def bump_version(value, part):
    major, minor, patch = map(int, value.split('.'))
    if part == 'major':
        return f'{major + 1}.0.0'
    if part == 'minor':
        return f'{major}.{minor + 1}.0'
    return f'{major}.{minor}.{patch + 1}'


def repository():
    remote = run(['git', 'remote', 'get-url', 'origin'], capture=True).stdout.strip()
    match = re.search(r'github\.com[:/]([^/]+)/([^/.]+)', remote)
    if not match:
        raise SystemExit(f'cannot parse GitHub remote: {remote}')
    owner = os.environ.get('GITHUB_OWNER', '').strip() or match.group(1)
    repo = match.group(2).removesuffix('.git')
    return owner, repo


def data_summary():
    data = json.loads((ROOT / 'data.json').read_text(encoding='utf-8'))
    sites = data.get('sites', [])
    types = Counter(x.get('type', '未知') for x in sites)
    regions = Counter(x.get('region', '未知') for x in sites)
    statuses = Counter(x.get('apiStatus', 0) for x in sites)
    return {
        'total': len(sites),
        '公益': types.get('公益', 0),
        '中转': types.get('中转', 0),
        '国内': regions.get('国内', 0),
        '国外': regions.get('国外', 0),
        'api_ok': statuses.get(200, 0),
        'api_key': statuses.get(401, 0) + statuses.get(403, 0),
    }


def release_body(version, notes):
    s = data_summary()
    lines = [
        f'## FreeAI Hub v{version}',
        '',
        '### 数据快照',
        f'- 第三方 API 站点：{s["total"]}',
        f'- 公益站：{s["公益"]} · 中转站：{s["中转"]}',
        f'- 国内：{s["国内"]} · 国外：{s["国外"]}',
        f'- API 探测：公开可读 {s["api_ok"]} · 需 Key {s["api_key"]}',
    ]
    if notes.strip():
        lines += ['', '### 本次变更', '', notes.strip()]
    lines += [
        '',
        '> 公益站和中转站均由第三方运营，API 可连通不代表模型质量、数据安全或持续可用。',
    ]
    return '\n'.join(lines) + '\n'


def update_changelog(version, body):
    date = dt.date.today().isoformat()
    section = f'## [{version}] - {date}\n\n{body.strip()}\n\n'
    if CHANGELOG.exists():
        text = CHANGELOG.read_text(encoding='utf-8')
    else:
        text = '# Changelog\n\n'
    if f'## [{version}]' in text:
        raise SystemExit(f'CHANGELOG already contains {version}')
    if text.startswith('# Changelog'):
        text = text.replace('# Changelog\n\n', '# Changelog\n\n' + section, 1)
    else:
        text = '# Changelog\n\n' + section + text
    CHANGELOG.write_text(text, encoding='utf-8')


def make_askpass(tmpdir):
    path = Path(tmpdir) / 'askpass.sh'
    path.write_text(
        '#!/bin/sh\n'
        'case "$1" in\n'
        '  *Username*) printf "%s\\n" "x-access-token" ;;\n'
        '  *Password*) printf "%s\\n" "$GITHUB_TOKEN" ;;\n'
        'esac\n',
        encoding='utf-8',
    )
    path.chmod(0o700)
    return path


def github_release(owner, repo, tag, version, body):
    token = os.environ.get('GITHUB_TOKEN', '').strip()
    if not token:
        raise SystemExit('GITHUB_TOKEN is required')
    payload = {
        'tag_name': tag,
        'name': f'v{version}',
        'body': body,
        'draft': False,
        'prerelease': False,
    }
    req = urllib.request.Request(
        f'https://api.github.com/repos/{owner}/{repo}/releases',
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Authorization': 'Bearer ' + token,
            'Accept': 'application/vnd.github+json',
            'X-GitHub-Api-Version': '2022-11-28',
            'User-Agent': 'free-ai-hub-release',
            'Content-Type': 'application/json',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            result = json.load(r)
            print(f'release created: {result.get("html_url")}')
    except urllib.error.HTTPError as e:
        print(e.read().decode('utf-8', 'ignore')[:1000], file=sys.stderr)
        raise SystemExit(f'GitHub release failed: HTTP {e.code}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('bump', nargs='?', choices=['patch', 'minor', 'major'], default='patch')
    parser.add_argument('--current', action='store_true', help='tag the current VERSION without bumping')
    parser.add_argument('--notes', default='', help='release notes text')
    parser.add_argument('--notes-file', help='read release notes from a UTF-8 file')
    parser.add_argument('--tag-prefix', default='v')
    args = parser.parse_args()

    current = read_version()
    version = current if args.current else bump_version(current, args.bump)
    tag = args.tag_prefix + version
    if run(['git', 'rev-parse', '--verify', '--quiet', tag], check=False, capture=True).returncode == 0:
        raise SystemExit(f'tag already exists: {tag}')

    notes = args.notes
    if args.notes_file:
        notes = Path(args.notes_file).read_text(encoding='utf-8')

    body = release_body(version, notes)
    VERSION_FILE.write_text(version + '\n', encoding='utf-8')
    update_changelog(version, body)

    owner, repo = repository()
    env = os.environ.copy()
    env['GITHUB_OWNER'] = owner
    run([sys.executable, 'scripts/build_site.py'], env=env)
    shutil.rmtree(ROOT / '_site', ignore_errors=True)

    run(['git', 'add', '-A'])
    if run(['git', 'diff', '--cached', '--quiet'], check=False).returncode != 0:
        run(['git', 'commit', '-m', f'Release v{version}'])
    run(['git', 'tag', '-a', tag, '-m', f'FreeAI Hub v{version}'])

    tmpdir = tempfile.mkdtemp(prefix='freeai-release-')
    try:
        askpass = make_askpass(tmpdir)
        push_env = env.copy()
        push_env['GIT_ASKPASS'] = str(askpass)
        push_env['GIT_TERMINAL_PROMPT'] = '0'
        run(['git', 'push', 'origin', 'HEAD:main'], env=push_env)
        run(['git', 'push', 'origin', tag], env=push_env)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    github_release(owner, repo, tag, version, body)
    print(f'released v{version} ({tag})')


if __name__ == '__main__':
    main()
