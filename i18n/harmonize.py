"""Make recurring labels read the same across translated batches.

python3 i18n/harmonize.py WORK   (WORK has in/P*.json and out/P*.en.json; out files are rewritten, *.bak kept)

Batches are translated in parallel, so short labels that recur inside longer units (status badges,
link labels, "Normal behavior:") can come back worded differently. Each rule applies only to units
whose Korean contains the Korean phrase, and replaces known variants with one wording.
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import i18n  # noqa: E402


def keep_case(canon):
    def rep(m):
        return canon[0].upper() + canon[1:] if m.group(0)[0].isupper() else canon[0].lower() + canon[1:]
    return rep


# (Korean phrase, [(variant regex, replacement)])
RULES = [
    ('요구 직접 대응', [(r'[Dd]irect(?: coverage of| match to| mapping to) the requirement',
                       keep_case('Directly addresses the requirement'))]),
    ('일부 대응', [(r'(?<=— )Partial (?:match|mapping|coverage)\b', 'Partially addresses the requirement'),
               (r'\bpartial coverage\b', 'partially addresses the requirement')]),
    ('설계 원칙 대응', [(r'(?<=— )(?:Mapping to a design principle|Design principle mapping)', 'Addresses a design principle')]),
    ('실행 결과 미연결', [(r'Not linked to (?:any )?run results?|No linked run results', 'No linked run result')]),
    ('부분 결과', [(r'(?<=· )Partial results\b|(?<=>)Partial results(?=<)', 'Partial result')]),
    ('관련 관측', [(r'(?<=· )Related observations\b|(?<=>)Related observations(?=<)', 'Related observation')]),
    ('확인할 체크리스트', [(r'Checklist items to verify|Checks to verify|Checklists to verify', 'Checklists to review')]),
    ('주요 확인사항', [(r'Key check(?:points?)?(?= \d)', 'Key checkpoint')]),
    ('근거 원문', [(r'(?:Original basis text|Full text of the basis|Original basis)(?=:)', 'Source text')]),
    ('독립', [(r'\bstandalone (protection )?checks?\b',
              lambda m: 'independent ' + (m.group(1) or '') + ('checks' if m.group(0).endswith('s') else 'check'))]),
    ('시험 보완', [(r'\b(\d+) (?:additional test items?|test adjustments?|supplementary tests?)\b',
                lambda m: m.group(1) + (' supplementary test' if m.group(1) == '1' else ' supplementary tests'))]),
    ('안정판 가이드', [(r'\bstable(?:-release)? guide\b', 'stable release guide')]),
    ('작업서', [(r'\bwork (?:orders|plans)\b', 'runbooks'), (r'\bwork (?:order|plan)\b', 'runbook')]),
    ('기존 소스 대조', [(r'Prior source comparison|Existing source comparison|Comparison with (?:the )?existing source'
                     r'|Previously compared sources', 'Previously compared source')]),
    ('관련 판본 점검', [(r'Related version check(?!s)|Related checks for this version', 'Related version checks')]),
    ('정상 동작:', [(r'Normal operation:', 'Normal behavior:')]),
    ('KISA AI 보안 안내서', [(r'KISA AI security guide', 'KISA AI Security Guide')]),
    ('공식 안내서 PDF', [(r'Official guide PDF,? p\. ?(\d+)', r'Official guide, PDF p. \1')]),
    ('서비스 제공자', [(r'\bService provider (\d)', r'Service providers \1')]),
    ('개발자', [(r'\bDeveloper (\d)', r'Developers \1')]),
    ('인쇄', [(r'\bprinted (pp?\.)', r'print \1')]),
    ('비교 기준', [(r'\((?:comparison baseline|compared against baseline) (v[\d.]+)\)', r'(compared against \1)')]),
    ('원복과 재시험', [(r'Restoration and retesting:|Restore and retest:', 'Restoration and retest:')]),
    ('설정·확인 방법:', [(r'How to configure and verify:', 'Setup and verification:')]),
    ('적용할 환경:', [(r'Where it applies:', 'Applicable environment:')]),
    ('정책과 담당·검사 위치:', [(r'Policy, owners,? and (?:check points|inspection points):', 'Policy, owners, and check locations:')]),
    ('호출 권한과 실패 경계:', [(r'Caller permissions and failure boundary:|Invocation rights and failure boundary:',
                         'Call permissions and failure boundaries:')]),
    ('공통 시험·판정 기준 적용', [(r'Common test and verdict criteria apply', 'Common tests and verdict criteria apply')]),
    ('연결할 점검과 증거', [(r'Related checks and evidence(?=:|<)', 'Checks and evidence to link')]),
    ('연결할 점검과 구현 위치', [(r'Related checks and implementation locations', 'Checks to link and implementation locations')]),
    ('추가 reader·실행 경로 확인', [(r'Check additional readers and execution paths\.', 'Additional reader and execution path checks.')]),
    ('필수 검사 결과 집행', [(r'Enforcement of required check results', 'Enforcing required check results')]),
    ('실제 사용의 무결성', [(r'Integrity in actual use', 'Integrity of what is actually used')]),
    ('실패 감지·상위 통지', [(r'Failure detection and notification to the parent', 'Failure detection and upstream notification')]),
    ('폐기 안내', [(r'\bdisposal guidance\b', 'decommissioning guide')]),
    ('NGINX SSL 지시어', [(r'NGINX SSL directive(?!s)', 'NGINX SSL directives')]),
    ('기준 배포', [(r'\breference deployment\b', 'baseline deployment')]),
    ('평가 방법의 적용 사례', [(r'worked example of the evaluation method', 'worked example of the assessment method')]),
    ('실행 최소 권한', [(r'Least privilege at runtime', 'Least privilege for execution')]),
    # phase 3: appendices and the threat map
    ('OWASP 대응 근거', [(r'Basis for the OWASP mapping', 'OWASP mapping basis')]),
    ('통합본', [(r'consolidated (?:review|draft|reference document|reference)\b', 'consolidated document')]),
    ('기업별 기준값', [(r'organization-specific (?:thresholds?|threshold values|criteria|baseline values)\b',
                    'organization-specific reference values')]),
    ('실행 전 준비', [(r'Pre-run preparation|\bBefore running(?=:)', 'Preparation before running')]),
    ('False 무시 RCE 보고', [(r'RCE reported \(False ignored\)', 'RCE reported despite trust_remote_code=False')]),
    ('자체-0', [(r'\bInternal-0', 'In-house-0')]),
    ('고시 별표 7', [(r'Public [Nn]otice,? Annex 7|Notice, Annex 7', 'Notice Annex 7')]),
    ('접점:', [(r'\bTouchpoints?:', 'Interface:')]),
    ('영향 별도 확인', [(r'Impact verified separately|Impact: check separately', 'Impact checked separately')]),
    ('조건부 연결', [(r'Conditional link\b', 'Conditional mapping')]),
]

# Short labels that fill a whole element (<span>, <th>, <summary>…) and recur across the appendices.
LEAF = re.compile(r'<(span|strong|b|em|a|summary|th|td|code|small|li|h[1-6]|dt|dd|caption|button|label)\b([^>]*)>([^<]+)</\1>')
LEAF_LABELS = {
    '원문': 'Original text',
    '접점:': 'Interface:',
    '조건부 연결 · 아래 상세 분류의 적용 조건 참조':
        'Conditional mapping · see the applicability conditions in the detailed classification below',
    '도출 당시 근거·사례와 하위시험 기록(GitHub)': 'Basis, cases and sub-test records from the time of derivation (GitHub)',
    '영향 별도 확인': 'Impact checked separately',
    '시나리오의 원인 분류 · 원인별 적용 조건 참조':
        'Cause classification for the scenario · see the applicability conditions for each cause',
    '이어지는 경로:': 'Follow-on path:',
    '시험에 반영할 교훈:': 'Lessons for testing:',
    '실행 기반': 'Runtime infrastructure',
}
LEAF_PATTERNS = [
    (re.compile(r'^(F\d+) 적용 근거$'), lambda m: f'{m.group(1)} applicability basis'),
    (re.compile(r'^고시 별표 7 PDF (\d+)쪽$'), lambda m: f'Notice Annex 7, PDF p. {m.group(1)}'),
]


def leaf_label(ko_text):
    ko_text = ko_text.strip()
    if ko_text in LEAF_LABELS:
        return LEAF_LABELS[ko_text]
    for pat, fn in LEAF_PATTERNS:
        m = pat.match(ko_text)
        if m:
            return fn(m)
    return None


def leaf_labels(ko, en):
    """Pair leaf elements in order (same tags and attributes) and give known labels their one wording."""
    ko_leaves, en_leaves = list(LEAF.finditer(ko)), list(LEAF.finditer(en))
    if [m.group(1, 2) for m in ko_leaves] != [m.group(1, 2) for m in en_leaves]:
        return en
    out, last = [], 0
    for mk, me in zip(ko_leaves, en_leaves):
        label = leaf_label(mk.group(3))
        if label:
            out.append(en[last:me.start(3)])
            out.append(label)
            last = me.end(3)
    out.append(en[last:])
    return ''.join(out)


def requirement_names(units):
    """Numbered requirement headings ('1.1 신원 인증·전달') give the one English name for link labels."""
    names = {}
    for _, ko, en in units:
        m, e = re.match(r'^\d\.\d{1,2} ([^<]{2,30})$', ko), re.match(r'^\d\.\d{1,2} ([^<]{2,80})$', en)
        if m and e:
            names[m.group(1)] = e.group(1)
    return names


def link_labels(ko, en, names):
    """<a href="X">requirement name</a>: use the heading's English text for the same link."""
    for m in re.finditer(r'<a ([^>]*)>([^<]+)</a>', ko):
        attrs, text = m.group(1), m.group(2).strip()
        if text not in names:
            continue
        pat = re.compile(r'(<a ' + re.escape(attrs) + r'>)([^<]+)(</a>)')
        en = pat.sub(lambda x: x.group(1) + names[text] + x.group(3), en, count=1)
    return en


TAGS = json.loads((Path(__file__).parent / 'tags.en.json').read_text(encoding='utf-8'))
TAG_SPAN = re.compile(r'(<span class="threat-tag[^"]*">)([^<]+)(</span>)')


def scenario_tags(ko, en):
    """Threat-tag spans read the same everywhere: pair the spans in order and use tags.en.json."""
    ko_tags = [m.group(2).strip() for m in TAG_SPAN.finditer(ko)]
    en_spans = list(TAG_SPAN.finditer(en))
    if not ko_tags or len(ko_tags) != len(en_spans):
        return en
    out, last = [], 0
    for kt, m in zip(ko_tags, en_spans):
        out.append(en[last:m.start(2)])
        out.append(TAGS.get(kt, m.group(2)))
        last = m.end(2)
    out.append(en[last:])
    return ''.join(out)


def main():
    work = Path(sys.argv[1])
    batches = [p for p in sorted((work / 'in').glob('*.json')) if p.stem not in ('CODE', 'MAPCODE')]
    data = []
    for p in batches:
        out_p = work / 'out' / (p.stem + '.en.json')
        src = json.loads(p.read_text(encoding='utf-8'))
        out = json.loads(out_p.read_text(encoding='utf-8'))
        data.append((p, out_p, src, out))
    tm_path = Path(__file__).parent / 'tm.en.json'
    tm = json.loads(tm_path.read_text(encoding='utf-8')) if tm_path.exists() else {}
    names = requirement_names([(None, k, v) for k, v in tm.items()])
    names.update(requirement_names([(r['i'], r['ko'], o['en']) for _, _, src, out in data
                                    for r, o in zip(src, out)]))
    changed = 0
    for p, out_p, src, out in data:
        en_by = {o['i']: o for o in out}
        before = json.dumps(out, ensure_ascii=False)
        for r in src:
            o = en_by[r['i']]
            en = o['en']
            for ko_phrase, subs in RULES:
                if ko_phrase in r['ko']:
                    for pat, rep in subs:
                        en = re.sub(pat, rep, en)
            if r['kind'] == 'html':
                en = link_labels(r['ko'], en, names)
                en = scenario_tags(r['ko'], en)
                en = leaf_labels(r['ko'], en)
            elif r['kind'] == 'text' and leaf_label(r['ko']):
                en = leaf_label(r['ko'])
            if en != o['en']:
                problems = i18n.check_unit(r['ko'], en, r['kind'])
                if problems:
                    print(f'{p.stem}#{r["i"]}: skipped, change would break the unit: {problems}')
                    continue
                o['en'] = en
                changed += 1
        if json.dumps(out, ensure_ascii=False) != before:
            shutil.copyfile(out_p, out_p.with_suffix('.json.bak'))
            out_p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'requirement names {len(names)}, units changed {changed}')


if __name__ == '__main__':
    main()
