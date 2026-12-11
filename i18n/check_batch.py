"""Check a translated batch: python3 i18n/check_batch.py IN.json OUT.json

IN  = [{"i": 0, "kind": "html|text|attr|code", "context": "...", "ko": "..."}, ...]
OUT = [{"i": 0, "en": "..."}, ...]
Prints one line per problem and a summary; exit status 1 when anything is wrong.
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import i18n  # noqa: E402

src = json.load(open(sys.argv[1], encoding='utf-8'))
out = {row['i']: row['en'] for row in json.load(open(sys.argv[2], encoding='utf-8'))}
problems = 0
# Labels the reader code looks for (i18n/pinned.tsv): exact labels and required sentence starts.
pinned = []
pinned_path = Path(__file__).parent / 'pinned.tsv'
if pinned_path.exists():
    for line in pinned_path.read_text(encoding='utf-8').splitlines()[1:]:
        ko, en, kind = line.split('\t')
        pinned.append((ko, en, kind))
plain = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s))).strip()
ENGINE_START = re.compile(r'^(vLLM|SGLang)(의|을|은|에서|·)')
for row in src:
    en = out.get(row['i'])
    if en is None or not en.strip():
        print(f"{row['i']}: missing")
        problems += 1
        continue
    for p in i18n.check_unit(row['ko'], en, row['kind']):
        print(f"{row['i']}: {p}")
        problems += 1
    ko_t, en_t = plain(row['ko']), plain(en)
    for ko, en_label, kind in pinned:
        if kind == 'exact' and ko_t == ko and en_t != en_label:
            print(f"{row['i']}: pinned label must be exactly {en_label!r}")
            problems += 1
        if kind == 'prefix' and ko_t.startswith(ko) and not en_t.startswith(en_label):
            print(f"{row['i']}: must start with {en_label!r}")
            problems += 1
        if kind == 'contains' and ko in ko_t and en_label.lower() not in en_t.lower():
            print(f"{row['i']}: must contain {en_label!r} (the fixed English for {ko!r})")
            problems += 1
    m = ENGINE_START.match(ko_t)
    # a pinned sentence start wins over the engine-name rule (the reader finds that paragraph by it)
    has_prefix = any(kind == 'prefix' and ko_t.startswith(ko) for ko, _, kind in pinned)
    if m and not has_prefix and not en_t.startswith(m.group(1) + ' '):
        print(f"{row['i']}: must start with '{m.group(1)} ' (engine name and a space)")
        problems += 1
extra = set(out) - {row['i'] for row in src}
if extra:
    print('unknown ids in output:', sorted(extra)[:10])
    problems += 1
print(f'{len(src)} units, {problems} problems')
sys.exit(1 if problems else 0)
