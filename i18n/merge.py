"""Merge translated batches into tm.en.json / code.en.json.

    python3 i18n/merge.py WORK_DIR

WORK_DIR/in/<batch>.json and WORK_DIR/out/<batch>.en.json are document/data batches. The CODE batch
holds the reader's string literals. Only units that pass check_unit are merged; problems are listed.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import i18n  # noqa: E402

work = Path(sys.argv[1])
tm_path, code_path = HERE / 'tm.en.json', HERE / 'code.en.json'
tm = json.loads(tm_path.read_text(encoding='utf-8')) if tm_path.exists() else {}
code = {row['lit']: row for row in json.loads(code_path.read_text(encoding='utf-8'))} if code_path.exists() else {}
added = rejected = 0
for src_file in sorted((work / 'in').glob('*.json')):
    out_file = work / 'out' / (src_file.stem + '.en.json')
    if not out_file.exists():
        print(f'{src_file.stem}: no output yet')
        continue
    src = json.loads(src_file.read_text(encoding='utf-8'))
    out = {row['i']: row for row in json.loads(out_file.read_text(encoding='utf-8'))}
    if src_file.stem == 'MAPCODE':
        continue  # code segments of the threat map: see code.map.en.json
    if src_file.stem == 'CODE':
        for row in src:
            res = out.get(row['i'])
            if res is None:
                continue
            code[row['lit']] = {'lit': row['lit'], 'action': res['action'], 'en': res.get('en', row['lit'])}
            added += 1
        continue
    for row in src:
        res = out.get(row['i'])
        en = res and res.get('en')
        problems = i18n.check_unit(row['ko'], en or '', row['kind']) if en else ['missing']
        if problems:
            rejected += 1
            print(f"{src_file.stem}#{row['i']}: {'; '.join(problems)}")
            continue
        tm[row['ko']] = en
        added += 1
tm_path.write_text(json.dumps(tm, ensure_ascii=False, indent=0, sort_keys=True), encoding='utf-8')
code_path.write_text(json.dumps(sorted(code.values(), key=lambda r: r['lit']), ensure_ascii=False, indent=0), encoding='utf-8')
print(f'merged {added}, rejected {rejected}; tm.en.json has {len(tm)} units, code.en.json {len(code)} literals')
