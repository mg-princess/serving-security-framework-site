"""Merge text-box geometry (slides/, from the PPTX), the English labels and per-shape overrides into
work/spec/<slide>.json, which page.js reads.  python3 i18n/figures/make_spec.py"""
import json
import pathlib

FIG = pathlib.Path(__file__).resolve().parent
figs = json.loads((FIG / 'figs.json').read_text(encoding='utf-8'))
labels = json.loads((FIG / 'labels.en.json').read_text(encoding='utf-8'))
over = json.loads((FIG / 'overrides.json').read_text(encoding='utf-8'))
(FIG / 'work' / 'spec').mkdir(parents=True, exist_ok=True)
for slide, cfg in figs.items():
    shapes = json.loads((FIG / 'slides' / f'{slide}.json').read_text(encoding='utf-8'))
    out = []
    for i, sh in enumerate(shapes):
        en = labels[slide].get(str(i))
        if en is None:
            raise SystemExit(f'{slide} shape {i} has no English label: {sh["text"]}')
        segs = [{'t': en, 's': 0}] if isinstance(en, str) else [{'t': t, 's': s} for t, s in en]
        out.append({'i': i, 'ko': sh['text'], 'box': sh['box'], 'body': sh['body'], 'paras': sh['paras'],
                    'en': segs, 'o': over.get(slide, {}).get(str(i), {})})
    spec = dict(cfg, slide=slide, shapes=out, fig=over.get(slide, {}).get('fig', {}))
    (FIG / 'work' / 'spec' / f'{slide}.json').write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding='utf-8')
print('specs written:', ', '.join(figs))
