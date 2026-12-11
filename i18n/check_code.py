"""Check translated code literals: python3 i18n/check_code.py IN.json OUT.json

IN  = [{"i", "lit", "count", "context"}]  (lit includes its quotes)
OUT = [{"i", "action": "translate"|"keep", "en": "<literal with the same quotes>"}]
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import i18n  # noqa: E402

src = json.load(open(sys.argv[1], encoding='utf-8'))
out = {row['i']: row for row in json.load(open(sys.argv[2], encoding='utf-8'))}
problems = 0


def report(i, msg):
    global problems
    problems += 1
    print(f'{i}: {msg}')


for row in src:
    res = out.get(row['i'])
    lit = row['lit']
    if res is None:
        report(row['i'], 'missing')
        continue
    if res.get('action') == 'keep':
        if res.get('en', lit) != lit:
            report(row['i'], 'keep but en differs')
        continue
    if res.get('action') != 'translate':
        report(row['i'], 'action must be translate or keep')
        continue
    en = res.get('en', '')
    q = lit[0]
    if not en or en[0] != q or en[-1] != q:
        report(row['i'], 'quotes changed')
        continue
    body = en[1:-1]
    # an unescaped closing quote inside the body would end the literal early
    if re.search(r'(?<!\\)(?:\\\\)*' + re.escape(q), body):
        report(row['i'], 'unescaped quote inside')
    if q != '`' and '\n' in body:
        report(row['i'], 'newline inside a quoted literal')
    if sorted(re.findall(r'\$\{[^}]*\}', lit)) != sorted(re.findall(r'\$\{[^}]*\}', en)):
        report(row['i'], '${...} expressions changed')
    if i18n.tag_skeleton(lit) != i18n.tag_skeleton(en):
        report(row['i'], 'markup changed')
    if i18n.HANGUL.search(re.sub(r'\$\{[^}]*\}', '', en)):
        report(row['i'], 'Korean left')
print(f'{len(src)} literals, {problems} problems')
sys.exit(1 if problems else 0)
