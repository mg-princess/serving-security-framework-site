#!/usr/bin/env python3
"""Build en/ from ko/ with the hand-written translations in this folder.

    python3 i18n/build_en.py

Inputs:
- ko/index.html and ko/위협지도_탐색.html, the Korean site
- i18n/tm.en.json, which maps Korean units in documents and data to English
- i18n/code.en.json, which maps Korean string literals in the reader code to English literals

Units with no translation stay Korean; the page then shows a notice. The build fails if markup, ids
or links differ from the Korean source anywhere, except in translated text.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE.parent
sys.path.insert(0, str(HERE))
import i18n  # noqa: E402
import jslits  # noqa: E402

SITE_URL = 'https://mg-princess.github.io/serving-security-framework-site/'
TITLE_KO, TITLE_EN = 'LLM 서빙엔진 보안 검증 프레임워크', 'LLM Serving Engine Security Verification Framework'
DESC_KO = ('이 프레임워크는 실제로 어떤 모델과 코드가 사용되는지, 요청 간 데이터가 분리되는지, 부하가 커져도 정상 요청을 '
           '처리할 수 있는지를 계획 및 설계부터 폐기까지 확인하도록 돕는다.')
DESC_EN = ('This framework helps you verify, from planning and design through decommissioning, which models and code '
           'actually run, whether data stays separated between requests, and whether legitimate requests are still '
           'served under load.')

# Static markup and styles outside the reader code: (Korean, English, expected count).
STATIC = [
    ('<html lang="ko">', '<html lang="en">', 1),
    (f'<title>{TITLE_KO}</title>', f'<title>{TITLE_EN}</title>', 1),
    (f'content="{DESC_KO}"', f'content="{DESC_EN}"', 3),
    (f'content="{TITLE_KO}"', f'content="{TITLE_EN}"', 3),
    ('<meta property="og:locale" content="ko_KR">', '<meta property="og:locale" content="en_US">', 1),
    ('<meta property="og:locale:alternate" content="en_US">', '<meta property="og:locale:alternate" content="ko_KR">', 1),
    (f'<meta property="og:url" content="{SITE_URL}ko/">', f'<meta property="og:url" content="{SITE_URL}en/">', 1),
    (f'<link rel="canonical" href="{SITE_URL}ko/">', f'<link rel="canonical" href="{SITE_URL}en/">', 1),
    (f'{SITE_URL}assets/og-card.png', f'{SITE_URL}assets/og-card-en.png', 2),
    ('aria-label="목차"', 'aria-label="Contents"', 1),
    ('aria-label="프레임워크 홈"', 'aria-label="Framework home"', 1),
    ('<span class="ui-brand-text">' + TITLE_KO + '</span>', '<span class="ui-brand-text">' + TITLE_EN + '</span>', 1),
    ('<button id="expand">상세 펼치기</button><button id="collapse">상세 접기</button>',
     '<button id="expand">Expand all</button><button id="collapse">Collapse all</button>', 1),
    ('<div class="ui-lang" role="group" aria-label="언어 선택"><a href="../ko/" hreflang="ko" lang="ko" aria-current="true">KOR</a><a href="../en/" hreflang="en" lang="en">ENG</a></div>',
     '<div class="ui-lang" role="group" aria-label="Language"><a href="../ko/" hreflang="ko" lang="ko">KOR</a><a href="../en/" hreflang="en" lang="en" aria-current="true">ENG</a></div>', 1),
    ('<div id="reader-mode-bar" aria-label="문서 선택"><a href="#view=framework">프레임워크</a><a href="#view=lifecycle">생애주기 점검</a><a href="#view=map">위협지도</a></div>',
     '<div id="reader-mode-bar" aria-label="Sections"><a href="#view=framework">Framework</a><a href="#view=lifecycle">Lifecycle checks</a><a href="#view=map">Threat map</a></div>', 1),
    ('aria-label="문서 목차"', 'aria-label="Contents"', 1),
    ('placeholder="문서 전체에서 검색" aria-label="문서 전체 검색"', 'placeholder="Search the framework and checks" aria-label="Search all documents"', 1),
    ('<strong>JavaScript를 켜야 내용을 볼 수 있습니다.</strong>', '<strong>Turn on JavaScript to see the content.</strong>', 1),
    ('<p>이 사이트는 브라우저에서 JavaScript로 프레임워크 본문과 점검 항목을 표시합니다. 브라우저 설정에서 JavaScript를 허용한 뒤 새로고침해 주세요.</p>',
     '<p>This site uses JavaScript to display the framework and its checks. Allow JavaScript in your browser settings, then reload the page.</p>', 1),
    ('© 2026 BBLS(번뜩번뜩작은별).<br>외부 인용 자료·이미지·오픈소스의 권리와 라이선스는 각 권리자에게 있습니다.',
     '© 2026 BBLS.<br>Rights and licenses for cited material, images and open-source software belong to their respective owners.', 1),
    ('최종 업데이트 <time></time>', 'Last updated <time></time>', 1),
    ('>GitHub 저장소</a>', '>GitHub repository</a>', 1),
    ('>의견 보내기</a>', '>Send feedback</a>', 1),
    ('content:"확대"', 'content:"Zoom"', 1),
    ('content:"위협지도를 불러오는 중…"', 'content:"Loading the threat map…"', 1),
]

# Documents and data that are translated (phases 1 to 3). A new document or data key joins these sets.
SCOPE_PAGES = {'README.md', '01_프레임워크_소개.md', '02_서빙구조와_보안위협.md', '03_보안목표와_보호기준.md',
               '04_정책과_운영책임.md', '05_환경확인과_점검준비.md', '07_시험수행과_결과판정.md',
               '부록_D_평가양식과_사례.md', '부록_G_판본과_확인범위.md',
               # phase 2
               '06_보안점검표와_보완방법.md', '참고자료/생명주기별_점검연결.md',
               # phase 3
               '부록_B_위협과_시나리오.md', '부록_C_정책과_점검근거.md', '부록_F_외부기준과_선행연구.md'}
SCOPE_DATA = {'readerLifecycle', 'readerLifecycleVerification', 'readerCheckOverview',
              # phase 2
              'readerGuideWorkflows', 'readerCommonReferences', 'readerGuideFieldRoles', 'readerPracticalFields',
              'readerPracticalEngineBasics', 'readerPracticalNotesData', 'readerProfileFindings',
              # phase 3
              'SCENARIO_TAGS', 'scenario-inline-tags'}

# Figures redrawn in English (assets/en/<same name>.png) for the translated documents.
EN_FIGURES = ['35d0846a7c75a72526e4867a', '4e03205531f3f03c20a686f7', 'd75fb66407df8eff93241ea9',
              'bd54beca86ac01dd66ff5f77', '2579fe979e537045ce519a70', '6f2b0d29bd38d552fb31a385',
              '32a502189f7f815ac47ab727']

# Reader code that reads document text: accept the English wording too (documents may still be Korean
# while their translation is pending). (old, new, expected count)
CODE_PATCHES = [
    (".replace(/^7장/,'Chapter 6')", ".replace(/^(?:7장|Chapter 7\\b)/,'Chapter 6')", 1),
    # '위협지도' is both a visible label and a legacy route key (doc=위협지도); translate the labels only.
    ("readerLink('map',{},'위협지도')", "readerLink('map',{},'Threat map')", 1),
    ("m==='map'?'위협지도':readerModes[m]", "m==='map'?'Threat map':readerModes[m]", 1),
    ("link('map',{},'위협지도',mode==='map')", "link('map',{},'Threat map',mode==='map')", 1),
    ("link('map',{},'위협지도',true)", "link('map',{},'Threat map',true)", 1),
    ("title='위협지도';", "title='Threat map';", 1),
    # The lifecycle data's topic.section is translated; keep the anchor id for both languages.
    # readerDecorateBody marks key paragraphs, decision headings and important phrases by their text.
    ("'진행 순서:'];", "'진행 순서:','Sequence:'];", 1),
    ("'수집 장애와 증거 부족의 판정']);", "'수집 장애와 증거 부족의 판정','When the policy is not yet defined','When an exception expires',"
     "'Verdicts for collection failures and insufficient evidence']);", 1),
    # English fragments of exactly the paragraphs the Korean phrases mark (each occurs once).
    ("'미확인으로 남긴다'];", "'미확인으로 남긴다','with approved models and code','leave the result as Unverified',"
     "'collection failed, record Unverified','could not be prepared as Not run and Unverified','Leave that scope as Unverified'];", 1),
    ("topic.section==='운영 전 시험'", "['운영 전 시험','Pre-operation tests'].includes(topic.section)", 1),
    # Protection area names (display only; chapter 6 is split by anchor ids).
    ("const chapter6Names=['인증·접근 통제','모델·소프트웨어 무결성','입력 검증·실행 안전','실행 상태 격리·재사용','정보·통신 보호',"
     "'서비스 가용성','구성·변경 관리','감사 기록·상태 확인'];",
     "const chapter6Names=['Authentication and access control','Model and software integrity','Input validation and execution safety',"
     "'Execution state isolation and reuse','Data and communication protection','Service availability',"
     "'Configuration and change management','Audit records and status checks'];", 1),
    # Phase 3: scenario cards (Appendix A) are organized by their paragraph labels. Normalize English labels to the
    # Korean keys the code compares, and show the label as written.
    ("const label=p=>p.querySelector(':scope > strong')?.textContent.trim().replace(/[:：]$/,'')||'';",
     "const rawLabel=p=>p.querySelector(':scope > strong')?.textContent.trim().replace(/[:：]$/,'')||'';"
     "const scenarioKo={'Actor and initial privileges':'주체·처음 가진 권한','Preconditions':'성립 조건','How it happens':'발생 과정',"
     "'Attack or failure situation':'공격·실패 상황','Where to protect':'방어 위치','Protective measures':'보호 조치',"
     "'Scope and conditions':'적용 범위와 조건','Normal behavior to verify':'확인할 정상 동작','Mechanism and situation':'발생 원리·상황',"
     "'Related protection areas':'관련 보호 분야','Protection requirements':'보호 요구','Implementation and review status':'구현·검토 현황',"
     "'Check and verdict criteria':'점검·판정 기준','Related checks':'관련 점검','Why it is classified this way':'해당 유형으로 분류한 이유',"
     "'Category':'분류','Threat type':'위협 유형','Reason for the STRIDE classification':'STRIDE 분류 이유',"
     "'When this classification applies':'해당 분류가 적용되는 조건','Actor':'주체',"
     "'Related basis and what the test verifies':'관련 근거와 시험에서 확인할 내용',"
     "'Violated protection conditions and impact':'위반되는 보호 조건과 영향'};"
     "const label=p=>{const t=rawLabel(p);return scenarioKo[t]||t;};", 1),
    ("th.textContent=name||label(p);", "th.textContent=name||rawLabel(p);", 1),
    ("row(execution,implementation,'구현·검토 현황')", "row(execution,implementation,'Implementation and review status')", 1),
    ("key==='발생 원리·상황'?'Attack or failure mechanism':key)", "key==='발생 원리·상황'?'Attack or failure mechanism':rawLabel(p))", 1),
    ("'해당 분류가 적용되는 조건':'STRIDE applicability conditions'}[key]||key)",
     "'해당 분류가 적용되는 조건':'STRIDE applicability conditions'}[key]||rawLabel(p))", 1),
    ("'위반되는 보호 조건과 영향':'Violated protection condition and impact'}[key]||key||'Details')",
     "'위반되는 보호 조건과 영향':'Violated protection condition and impact'}[key]||rawLabel(p)||'Details')", 1),
    # Figure zoom finds its figures by alt text.
    ("'서빙엔진의 주요 구성요소와 요청·응답 경로':'Main serving engine components'};",
     "'서빙엔진의 주요 구성요소와 요청·응답 경로':'Main serving engine components',"
     "'Main components of the serving engine and the request and response paths':'Main serving engine components'};", 1),
    # Phase 2: the check pages (06) and the lifecycle reference are English now. The reader finds table rows,
    # headings and paragraphs by their wording; accept the pinned English wording (i18n/pinned.tsv) as well.
    ("const labels=['점검 대상','점검 방법','판정 기준','보완 방법'];",
     "const labels=['점검 대상','점검 방법','판정 기준','보완 방법','Check target','Check method','Verdict criteria','Remediation'];", 1),
    ("&&node.querySelector(':scope > summary')?.textContent==='세부시험과 구현 근거');",
     "&&['세부시험과 구현 근거','Detailed tests and implementation basis'].includes(node.querySelector(':scope > summary')?.textContent));", 1),
    ("const rows=new Map([...table.tBodies[0].rows].map(row=>[row.cells[0].textContent.trim(),row.cells[1]]));",
     "const rows=new Map([...table.tBodies[0].rows].map(row=>[({'Applies to':'적용 대상','Recommended settings and actions':'권장 설정·조치',"
     "'Verdict criteria':'판정 기준','How to verify':'확인 방법','Records to keep':'남길 자료'})[row.cells[0].textContent.trim()]"
     "||row.cells[0].textContent.trim(),row.cells[1]]));", 1),
    ("['적용 대상',overview.target],", "['Applies to',overview.target],", 1),
    ("const settings=readerCheckFolder('권장 설정·조치');", "const settings=readerCheckFolder('Recommended settings and actions');", 1),
    ("const verdict=readerCheckFolder('판정 기준');", "const verdict=readerCheckFolder('Verdict criteria');", 1),
    ("const extra=readerCheckFolder('세부시험과 구현 근거');", "const extra=readerCheckFolder('Detailed tests and implementation basis');", 1),
    ("const trialHeadings=new Set(['시험 준비','시험에서 확인할 내용','시험 순서']);",
     "const trialHeadings=new Set(['시험 준비','시험에서 확인할 내용','시험 순서','Test preparation','What the test verifies','Test steps']);", 1),
    ("if(heading==='기능·환경별 시험'){", "if(heading==='기능·환경별 시험'||heading==='Tests by feature and environment'){", 1),
    ("if(heading==='담당자와 시험 준비'||", "if(heading==='담당자와 시험 준비'||heading==='Owners and test preparation'||", 1),
    ("if(heading==='요구의 근거와 구체화'||heading==='함께 확인할 보호 요구'||heading==='관련 보안 기준'){",
     "if(heading==='요구의 근거와 구체화'||heading==='함께 확인할 보호 요구'||heading==='관련 보안 기준'"
     "||heading==='Basis and details of the requirement'||heading==='Protection requirements to verify together'"
     "||heading==='Related security standards'){", 1),
    ("heading.startsWith('관련 근거:')", "/^(관련 근거:|Related basis:)/.test(heading)", 1),
    ("if(heading==='따로 기록할 결과'||", "if(heading==='따로 기록할 결과'||heading==='Results to record separately'||", 1),
    ("const destination=summary==='보존된 실행 결과'?evidence:trial;",
     "const destination=(summary==='보존된 실행 결과'||summary==='Preserved run results')?evidence:trial;", 1),
    ("node.textContent.trim().startsWith('점검 결과:')", "/^(점검 결과:|Check result:)/.test(node.textContent.trim())", 1),
    ("node.textContent.trim().startsWith('부록 B · 코드 실행 제한')",
     "/^(부록 B · 코드 실행 제한|Appendix B · Code execution restrictions)/.test(node.textContent.trim())", 1),
    ("readerCheckBlock('남길 자료',...rows.get('남길 자료').childNodes)",
     "readerCheckBlock('Records to keep',...rows.get('남길 자료').childNodes)", 1),
    ("if(link.textContent.trim()!=='설정·실행 방법 펼쳐 보기')continue;",
     "if(!['설정·실행 방법 펼쳐 보기','Show setup and run steps'].includes(link.textContent.trim()))continue;", 1),
    ("if(heading.startsWith('관련 위협 시나리오')){", "if(/^(관련 위협 시나리오|Related threat scenarios)/.test(heading)){", 1),
    # Engine and version profile: split document sections by their wording.
    ("r.querySelector('th')?.textContent.trim()==='코드에서 확인한 차이'",
     "['코드에서 확인한 차이','Differences confirmed in code'].includes(r.querySelector('th')?.textContent.trim())", 1),
    ("[['코드에서 확인한 차이',f.source_finding],['수행 방법',f.procedure],",
     "[['Differences confirmed in code',f.source_finding],['How to perform',f.procedure],", 1),
    ("if(th.textContent.trim()==='수행 방법')th.textContent=", "if(['수행 방법','How to perform'].includes(th.textContent.trim()))th.textContent=", 1),
    ("text.startsWith('실행 안내')", "/^(실행 안내|Run guide)/.test(text)", 1),
    ("!/Docker|Compose|Kubernetes|TP·PP|TP · PP/.test(text)", "!/Docker|Compose|Kubernetes|TP·PP|TP · PP|TP, PP/.test(text)", 1),
    ("/^vLLM 서비스의 환경 파일/.test(t)", "/^(vLLM 서비스의 환경 파일|In the vLLM service environment file)/.test(t)", 1),
    ("/^SGLang은 \\/etc\\/serving\\//.test(t)",
     "/^(SGLang은 \\/etc\\/serving\\/|For SGLang, set the following keys in \\/etc\\/serving\\/)/.test(t)", 1),
    ("/^아래는 두 엔진|^허용 역할|^보완·복원|^설정·인증 근거/.test(t)",
     "/^아래는 두 엔진|^허용 역할|^보완·복원|^설정·인증 근거|^Below is the minimal request|^First verify that permitted roles"
     "|^Remediation and restoration\\.|^Configuration and authentication basis:/.test(t)", 1),
    ("t.startsWith('실행과 기대 결과.')&&t.includes('SGLang')",
     "/^(실행과 기대 결과\\.|Run and expected result\\.)/.test(t)&&t.includes('SGLang')", 1),
    ("/^vLLM\\s+적용 자료/.test(t)", "/^vLLM\\s+(적용 자료|reference materials)/.test(t)", 1),
    ("/^SGLang\\s+적용 자료/.test(t)", "/^SGLang\\s+(적용 자료|reference materials)/.test(t)", 1),
    ("/^(vLLM|SGLang) 적용 자료|^다른 엔진과 버전/",
     "/^(vLLM|SGLang) (적용 자료|reference materials)|^다른 엔진과 버전|^Applying to other engines and versions/", 1),
    # Guide: stage 6 reuses stage 5 groups with recovery wording.
    ("replaceAll('변경 영향과 시험 선정','Selecting checks by recovery target');",
     "replaceAll('변경 영향과 시험 선정','Selecting checks by recovery target')"
     ".replace(/^If you change /,'If you restore or reapply ').replaceAll('Change impact and test selection','Selecting checks by recovery target');", 1),
    # Table cell labels shown on narrow screens.
    ("'<tr><td data-label=\"담당자\">'", "'<tr><td data-label=\"Owner\">'", 2),
    ("'</td><td data-label=\"수행할 일\">'", "'</td><td data-label=\"What to do\">'", 3),
    ("'<tr><td data-label=\"업무\">'", "'<tr><td data-label=\"Task\">'", 1),
    ("'</td><td data-label=\"남길 자료\">'", "'</td><td data-label=\"Records to keep\">'", 1),
    # Highlighted phrases in check pages: the English wording of the same instructions.
    (".join('|'));\n const walker", ".join('|')+'|[Ll]eave (?:[\\\\w-]+ ){0,6}?as (?:separately )?Unverified|[Rr]estrict new requests"
     "|admission (?:[\\\\w-]+ ){0,3}?must remain restricted|[Aa]dmission limits must stay in place');\n const walker", 1),
]


# The threat map page (ko/위협지도_탐색.html): head text, markup, its data JSON, the scenario card fronts in its
# code, and UI text inside its code (code.map.en.json, by exact segment).
MAP_FILE = '위협지도_탐색.html'
MAP_DESC_KO = '서빙 구조에서 보호 자산·공격자·위협 시나리오와 관련 점검을 찾아볼 수 있다.'
MAP_DESC_EN = 'Explore the protected assets, attackers, threat scenarios and related checks in the serving architecture.'
MAP_HEAD = [
    ('<html lang="ko">', '<html lang="en">', 1),
    ('<title>서빙엔진 위협 탐색</title>', '<title>Serving engine threat explorer</title>', 1),
    (f'content="{MAP_DESC_KO}"', f'content="{MAP_DESC_EN}"', 2),
    ('<meta property="og:locale" content="ko_KR">', '<meta property="og:locale" content="en_US">', 1),
    ('<meta property="og:title" content="서빙엔진 위협 탐색">', '<meta property="og:title" content="Serving engine threat explorer">', 1),
    ('/ko/%EC%9C%84%ED%98%91%EC%A7%80%EB%8F%84_%ED%83%90%EC%83%89.html"',
     '/en/%EC%9C%84%ED%98%91%EC%A7%80%EB%8F%84_%ED%83%90%EC%83%89.html"', 1),
    ('/assets/og-card.png"', '/assets/og-card-en.png"', 1),
    ('<meta property="og:image:alt" content="LLM 서빙엔진 보안 검증 프레임워크">',
     f'<meta property="og:image:alt" content="{TITLE_EN}">', 1),
]
# The map's view switch names whole views; elsewhere these words name one item.
MAP_MARKUP_TM = {'보호 자산': 'Protected assets', '신뢰 경계': 'Trust boundaries'}
MAP_FIGURES = ['dfd-overview', 'dfd-models', 'dfd-requests', 'dfd-operations', '35d0846a7c75a72526e4867a']
CARD_FRONT = 'const scenarioCardFront='
# Layout for longer English names. Component names are about twice as wide as in Korean, so they ran past
# their zone boxes and the left edge of the attacker view. Names longer than 16 characters break into two
# balanced lines, the selection ring grows to fit, and text placed under a name (asset ids in the checklist
# overview, the caller label in the attacker view) moves down by the extra line.
MAP_LAYOUT = [
    ("(()=>{'use strict';\n",
     "(()=>{'use strict';\nconst labelLines=s=>{if(s.length<=16)return [s];const w=s.split(' ');let best=null;"
     "for(let i=1;i<w.length;i++){const a=w.slice(0,i).join(' '),b=w.slice(i).join(' '),m=Math.max(a.length,b.length);"
     "if(!best||m<best[0])best=[m,a,b];}return best?[best[1],best[2]]:[s];};\n", 1),
    ('<rect class="selection-ring" x="${cx-94}" y="${y-10}" width="188" height="${n.name_y-y+23}" rx="12"/>',
     '<rect class="selection-ring" x="${cx-100}" y="${y-10}" width="200" '
     'height="${n.name_y-y+23+(labelLines(n.label).length-1)*22}" rx="12"/>', 1),
    ('<text class="component-label" x="${cx}" y="${n.name_y}" text-anchor="middle">${esc(n.label)}</text>',
     '<text class="component-label" x="${cx}" y="${n.name_y}" text-anchor="middle">'
     '${labelLines(n.label).map((l,i)=>`<tspan x="${cx}"${i?\' dy="1.1em"\':\'\'}>${esc(l)}</tspan>`).join(\'\')}</text>', 1),
    # text placed under a component name moves down by the extra line
    ('y="${caller.name_y+36}"', 'y="${caller.name_y+36+(labelLines(caller.label).length-1)*22}"', 1),
    ("label.setAttribute('y',n.name_y+30);",
     "label.setAttribute('y',n.name_y+30+(labelLines(n.label).length-1)*22);", 1),
]
# Zones grow so the moved asset ids stay inside them: (extra height, how far the zone name moves down).
# The "Observability and retention" name sits at the bottom of its zone, so it moves below the ids.
MAP_ZONE_GROW = {'organization': (22, 0), 'engine': (14, 0), 'observe': (36, 36)}


def enc_lt(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')


def shape(obj):
    """Keys and list lengths of a JSON value, to check that translation kept its structure."""
    if isinstance(obj, dict):
        return {k: shape(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [shape(v) for v in obj]
    return type(obj).__name__


def build_map(tm, seg_table):
    src = (SITE / 'ko' / MAP_FILE).read_text(encoding='utf-8')
    page = apply_static(src, MAP_HEAD)
    stats = {'missing': 0, 'segments': 0, 'segments_missing': 0}

    tag = '<script type="application/json" id="data">'
    d0 = page.find(tag)
    d1 = page.find('</script>', d0)
    data = json.loads(page[d0 + len(tag):d1])
    before = shape(data)
    for path, text in list(i18n.walk_strings(data)):
        new, missing = i18n.translate_string(text, tm)
        stats['missing'] += len(missing)
        if new != text:
            i18n.set_path(data, path, new)
    if shape(data) != before:
        sys.exit('threat map data changed shape')
    grown = 0
    for group in data['interactive_graph']['groups']:
        if group['id'] in MAP_ZONE_GROW:
            extra, label_down = MAP_ZONE_GROW[group['id']]
            group['height'] += extra
            group['label_y'] += label_down
            grown += 1
    if grown != len(MAP_ZONE_GROW):
        sys.exit('threat map zone to resize not found')
    page = page[:d0 + len(tag)] + enc_lt(data) + page[d1:]

    # markup outside script and style blocks (the same masking the units were extracted with)
    b0 = page.find('<body')
    hidden = []

    def hide(m):
        hidden.append(m.group(0))
        return '<' + m.group(1) + '></' + m.group(1) + '>'
    body = re.sub(r'<(script|style)\b[^>]*>.*?</\1>', hide, page[b0:], flags=re.S)
    body_en, missing = i18n.apply(body, {**tm, **MAP_MARKUP_TM})
    stats['missing'] += len(missing)
    if skeleton(body_en) != skeleton(body):
        sys.exit('threat map markup changed')
    restore = iter(hidden)
    body_en = re.sub(r'<(script|style)></\1>', lambda m: next(restore), body_en)
    page = page[:b0] + body_en

    # code: the scenario card fronts are JSON; other Korean text is replaced segment by segment, in every block
    for cs, ce in reversed([b for b in jslits.script_blocks(page)]):
        code = page[cs:ce]
        f0 = f1 = -1
        edits = []
        if CARD_FRONT in code:
            f0 = code.find(CARD_FRONT) + len(CARD_FRONT)
            f1 = code.find('};', f0) + 1
            front = json.loads(code[f0:f1])
            for key, html in front.items():
                new, missing = i18n.apply(html, tm)
                stats['missing'] += len(missing)
                front[key] = new
            edits.append((f0, f1, enc_lt(front)))
        for a, b, lit in jslits.literals(code):
            if f0 <= a < f1:
                continue
            for x, y in jslits.text_ranges(code, a, b):
                raw = code[x:y]
                if not i18n.HANGUL.search(raw):
                    continue
                if raw in seg_table:
                    edits.append((x, y, seg_table[raw]))
                    stats['segments'] += 1
                else:
                    stats['segments_missing'] += 1
        edits.sort(key=lambda t: t[0], reverse=True)
        for x, y, new in edits:
            code = code[:x] + new + code[y:]
        page = page[:cs] + code + page[ce:]

    page = apply_static(page, MAP_LAYOUT)

    for name in MAP_FIGURES:
        if not (SITE / 'assets' / 'en' / f'{name}.png').exists():
            sys.exit(f'missing English figure assets/en/{name}.png')
        page = page.replace(f'../assets/{name}.png', f'../assets/en/{name}.png')
    return page, stats


def apply_static(text, table):
    for ko, en, n in table:
        found = text.count(ko)
        if found != n:
            sys.exit(f'static string expected {n} times, found {found}: {ko[:70]}')
        text = text.replace(ko, en)
    return text


def script_spans(text):
    return [(m.start(1), m.end(1)) for m in re.finditer(r'<script[^>]*>(.*?)</script>', text, flags=re.S)]


def apply_code(suffix, table):
    """Replace Korean literals inside <script> blocks only."""
    spans = script_spans(suffix)
    out, last, stats = [], 0, {'applied': 0, 'absent': []}
    for start, end in spans:
        out.append(suffix[last:start])
        code = suffix[start:end]
        for row in table:
            if row.get('action') != 'translate' or row['en'] == row['lit']:
                continue
            n = code.count(row['lit'])
            if n:
                code = code.replace(row['lit'], row['en'])
                stats['applied'] += n
        out.append(code)
        last = end
    out.append(suffix[last:])
    return ''.join(out), stats


INLINE = {'a', 'abbr', 'b', 'br', 'cite', 'code', 'dfn', 'em', 'i', 'kbd', 'mark', 'q', 's', 'samp', 'small', 'span',
          'strong', 'sub', 'sup', 'time', 'u', 'var', 'wbr'}


def skeleton(fragment):
    """Markup without text and without translatable attribute values, for whole-page comparison.

    Block structure must match in order. English word order may move inline tags (code, a, strong) inside
    a sentence, so inline tags only have to match as a multiset."""
    tags = re.findall(r'<(/?[a-zA-Z][\w-]*)([^>]*)>', fragment)
    blocks, inline = [], []
    for name, attrs in tags:
        attrs = re.sub(r'\s(' + '|'.join(i18n.TRANSLATABLE_ATTRS) + r')\s*=\s*("[^"]*"|\'[^\']*\')', ' ', attrs)
        item = name.lower() + ' ' + ' '.join(attrs.split())
        (inline if name.lower().lstrip('/') in INLINE else blocks).append(item)
    return blocks, sorted(inline)


def main():
    tm = json.loads((HERE / 'tm.en.json').read_text(encoding='utf-8')) if (HERE / 'tm.en.json').exists() else {}
    code_table = json.loads((HERE / 'code.en.json').read_text(encoding='utf-8')) if (HERE / 'code.en.json').exists() else []
    ko_page = (SITE / 'ko' / 'index.html').read_text(encoding='utf-8')
    prefix, data, suffix = i18n.split_page(ko_page)

    report = {'pages': {}, 'missing_units': 0}
    for doc, page in data['pages'].items():
        # Every title is translated so the sidebar reads in one language; bodies only once their
        # document is in scope (short units shared with other documents must not leak into them).
        page['title'] = tm.get(page['title'], page['title'])
        if doc not in SCOPE_PAGES:
            continue
        html_en, missing = i18n.apply(page['html'], tm)
        if skeleton(html_en) != skeleton(page['html']):
            sys.exit(f'markup changed in {doc}')
        for name in EN_FIGURES:
            if not (SITE / 'assets' / 'en' / f'{name}.png').exists():
                sys.exit(f'missing English figure assets/en/{name}.png')
            html_en = html_en.replace(f'../assets/{name}.png', f'../assets/en/{name}.png')
        page['html'] = html_en
        page['text'] = i18n.strip_text(html_en)
        report['pages'][doc] = len(missing)
        report['missing_units'] += len(missing)
    for key, value in data.items():
        if key not in SCOPE_DATA:
            continue
        for path, text in list(i18n.walk_strings(value)):
            new, missing = i18n.translate_string(text, tm)
            if new != text:
                if re.search(r'<[a-zA-Z]', text) and skeleton(new) != skeleton(text):
                    sys.exit(f'markup changed in data {key} {path}')
                i18n.set_path(value, path, new)
    blob = i18n.enc(data)

    # Head, header, sidebar, noscript notice and footer come before the data; the UI styles after it.
    prefix = apply_static(prefix, [row for row in STATIC if not row[0].startswith('content:"')])
    suffix, stats = apply_code(suffix, code_table)
    suffix = apply_static(suffix, [row for row in STATIC if row[0].startswith('content:"')])
    for old, new, n in CODE_PATCHES:
        if suffix.count(old) != n:
            print(f'note: code patch not applied (found {suffix.count(old)}): {old}')
        else:
            suffix = suffix.replace(old, new)
    page_en = prefix + blob + suffix

    # Every script block must still parse.
    for i, (s, e) in enumerate(script_spans(page_en)):
        code = page_en[s:e]
        r = subprocess.run(['node', '-e', 'new Function(require("fs").readFileSync(0,"utf8"))'], input=code,
                           text=True, capture_output=True)
        if r.returncode:
            sys.exit(f'script block {i} does not parse after translation: {r.stderr[:300]}')

    out_dir = SITE / 'en'
    out_dir.mkdir(exist_ok=True)
    (out_dir / 'index.html').write_text(page_en, encoding='utf-8')
    seg_path = HERE / 'code.map.en.json'
    seg_table = {r['seg']: r['en'] for r in json.loads(seg_path.read_text(encoding='utf-8'))} if seg_path.exists() else {}
    map_en, map_stats = build_map(tm, seg_table)
    for i, (s, e) in enumerate(script_spans(map_en)):
        r = subprocess.run(['node', '-e', 'new Function(require("fs").readFileSync(0,"utf8"))'], input=map_en[s:e],
                           text=True, capture_output=True)
        if r.returncode and 'application/json' not in map_en[max(0, s - 60):s]:
            sys.exit(f'threat map script block {i} does not parse after translation: {r.stderr[:300]}')
    (out_dir / MAP_FILE).write_text(map_en, encoding='utf-8')
    print(f"en/{MAP_FILE} written: units still Korean {map_stats['missing']}, code segments replaced "
          f"{map_stats['segments']}, not translated {map_stats['segments_missing']}, "
          f"Hangul left in file {len(i18n.HANGUL.findall(map_en)):,}")
    left = len(i18n.HANGUL.findall(page_en))
    print(f"en/index.html written: {len(page_en.encode())/1e6:.1f} MB, code literals replaced {stats['applied']}, "
          f"document units still Korean {report['missing_units']}, Hangul left in file {left:,}")
    for doc, n in report['pages'].items():
        if n:
            print(f'  {doc}: {n} units not translated')


if __name__ == '__main__':
    main()
