"""Check translated code segments: python3 i18n/check_segments.py IN.json OUT.json

IN  = [{"i", "seg", "quote", "count", "context"}]   seg is text inside a JS string or template literal,
                                                   without its quotes and without any ${...} part
OUT = [{"i", "en"}]
The English replaces the segment in place, so it must stay valid inside the same kind of literal.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import i18n  # noqa: E402

src = json.load(open(sys.argv[1], encoding='utf-8'))
out = {row['i']: row.get('en') for row in json.load(open(sys.argv[2], encoding='utf-8'))}
problems = 0


def report(i, msg):
    global problems
    problems += 1
    print(f'{i}: {msg}')


for row in src:
    i, seg, q = row['i'], row['seg'], row['quote']
    en = out.get(i)
    if en is None or (en == '' and seg.strip() not in ('개',)):
        report(i, 'missing')
        continue
    if en == seg and re.fullmatch(r'[\w./-]+\.md', seg):
        continue  # a document key such as 06_….md stays as it is
    if re.search(r'(?<!\\)(?:\\\\)*' + re.escape(q), en):
        report(i, f'unescaped {q} inside (escape it as \\{q})')
    if q == '`' and '${' in en:
        report(i, '${ inside a template segment')
    if q != '`' and '\n' in en:
        report(i, 'newline inside a quoted string')
    lead_ko, lead_en = re.match(r'\s*', seg).group(0), re.match(r'\s*', en).group(0)
    trail_ko, trail_en = re.search(r'\s*$', seg).group(0), re.search(r'\s*$', en).group(0)
    # English may add a space (after a number: "3 selected"), but must keep the ones the code relies on
    if not (lead_en.startswith(lead_ko) and trail_en.endswith(trail_ko)):
        report(i, 'leading or trailing spaces removed (they join this text to the code around it)')
    if i18n.tag_skeleton(seg) != i18n.tag_skeleton(en):
        report(i, 'markup changed')
    if i18n.HANGUL.search(en):
        report(i, 'Korean left')
extra = set(out) - {row['i'] for row in src}
if extra:
    report('-', f'unknown ids {sorted(extra)[:10]}')
print(f'{len(src)} segments, {problems} problems')
sys.exit(1 if problems else 0)
