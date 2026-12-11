"""Translation units for the reader: extract Korean text without touching markup, put translations back.

Translations are written by hand (by people or an assistant), stored in tm.en.json as
{"<Korean unit>": "<English unit>"}. This module only finds units and swaps them in; it never
translates anything itself.

A unit is the inner HTML of a text block (p, li, td, h2, ...) that has no block-level children, or a
run of inline content between block children. Inline tags inside a unit stay in the unit, so a
translator can reorder them for English word order; check_unit() verifies they all survive.
"""
import html as htmlmod
import json
import re
from html.parser import HTMLParser

HANGUL = re.compile(r'[가-힣]')
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
CONTAINERS = {'body', 'dialog', 'div', 'section', 'article', 'aside', 'header', 'footer', 'main', 'nav', 'ul', 'ol', 'dl', 'table',
              'thead', 'tbody', 'tfoot', 'tr', 'details', 'figure', 'form', 'fieldset', 'select', 'colgroup', 'svg'}
TEXT_BLOCKS = {'p', 'li', 'td', 'th', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'dt', 'dd', 'summary', 'figcaption',
               'caption', 'blockquote', 'legend', 'label', 'button', 'option', 'pre'}
BLOCK_LEVEL = CONTAINERS | TEXT_BLOCKS | {'hr'}
TRANSLATABLE_ATTRS = {'alt', 'title', 'aria-label', 'placeholder'}


class _Node:
    __slots__ = ('tag', 'attrs', 'start', 'inner_start', 'inner_end', 'end', 'children', 'parent')

    def __init__(self, tag, attrs, start, inner_start, parent):
        self.tag, self.attrs, self.start, self.inner_start, self.parent = tag, attrs, start, inner_start, parent
        self.inner_end = self.end = None
        self.children = []


class _Text:
    __slots__ = ('start', 'end')

    def __init__(self, start, end):
        self.start, self.end = start, end


class _TreeBuilder(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.src = source
        self.lines = [0]
        for m in re.finditer('\n', source):
            self.lines.append(m.end())
        self.root = _Node('#root', [], 0, 0, None)
        self.stack = [self.root]

    def _off(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def handle_starttag(self, tag, attrs):
        start = self._off()
        end = start + len(self.get_starttag_text())
        node = _Node(tag, attrs, start, end, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag in VOID:
            node.inner_end = node.end = end
        else:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        start = self._off()
        end = start + len(self.get_starttag_text())
        node = _Node(tag, attrs, start, end, self.stack[-1])
        node.inner_end = node.end = end
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag):
        start = self._off()
        end = self.src.index('>', start) + 1
        if not any(n.tag == tag for n in self.stack[1:]):
            return  # stray end tag
        while self.stack[-1].tag != tag:  # implicitly closed elements (<p>, <li>)
            open_node = self.stack.pop()
            open_node.inner_end = open_node.end = start
        node = self.stack.pop()
        node.inner_end, node.end = start, end

    def handle_data(self, data):
        start = self._off()
        # convert_charrefs merges entities into data; find the raw span up to the next tag.
        nxt = self.src.find('<', start)
        end = len(self.src) if nxt < 0 else nxt
        parent = self.stack[-1]
        if parent.children and isinstance(parent.children[-1], _Text) and parent.children[-1].end >= start:
            parent.children[-1].end = max(parent.children[-1].end, end)
        else:
            parent.children.append(_Text(start, end))

    def close_all(self):
        self.close()
        while len(self.stack) > 1:
            node = self.stack.pop()
            node.inner_end = node.end = len(self.src)
        self.root.inner_end = self.root.end = len(self.src)
        return self.root


def parse(source):
    builder = _TreeBuilder(source)
    builder.feed(source)
    return builder.close_all()


def _has_hangul_text(src, start, end):
    """Hangul in text content (not inside tags or attribute values)."""
    return bool(HANGUL.search(re.sub(r'<[^>]*>', '', src[start:end])))


def _trim(src, start, end):
    while start < end and src[start].isspace():
        start += 1
    while end > start and src[end - 1].isspace():
        end -= 1
    return start, end


def units(source):
    """[(start, end, kind)] spans in source to translate; kind is 'html', 'code' or 'attr'."""
    out = []
    root = parse(source)

    def attr_units(node):
        if node.tag in ('#root',):
            return
        tag_text = source[node.start:node.inner_start]
        for name, value in node.attrs:
            if name in TRANSLATABLE_ATTRS and value and HANGUL.search(value):
                m = re.search(r'\s' + re.escape(name) + r'\s*=\s*("([^"]*)"|\'([^\']*)\')', tag_text)
                if m:
                    group = 2 if m.group(2) is not None else 3
                    out.append((node.start + m.start(group), node.start + m.end(group), 'attr'))

    def run_units(node):
        run = []

        def flush():
            if not run:
                return
            s, e = _trim(source, run[0].start, run[-1].end)
            if s < e and _has_hangul_text(source, s, e):
                out.append((s, e, 'html'))
            else:
                # no text to translate, but inline elements (an img) may still carry alt/title
                for item in run:
                    if isinstance(item, _Node):
                        attrs_deep(item)
            run.clear()

        for child in node.children:
            if isinstance(child, _Node) and child.tag in BLOCK_LEVEL:
                flush()
                walk(child)
            else:
                run.append(child)
        flush()

    def attrs_deep(node):
        attr_units(node)
        for child in node.children:
            if isinstance(child, _Node):
                attrs_deep(child)

    def walk(node):
        attr_units(node)
        if node.tag == 'pre':
            s, e = _trim(source, node.inner_start, node.inner_end)
            if s < e and _has_hangul_text(source, s, e):
                out.append((s, e, 'code'))
            return
        block_children = any(isinstance(c, _Node) and c.tag in BLOCK_LEVEL for c in node.children)
        if node.tag in TEXT_BLOCKS and not block_children:
            s, e = _trim(source, node.inner_start, node.inner_end)
            if s < e and _has_hangul_text(source, s, e):
                out.append((s, e, 'html'))
                # attributes of inline descendants are inside the unit
            else:
                for child in node.children:
                    if isinstance(child, _Node):
                        attrs_deep(child)
            return
        if node.tag not in BLOCK_LEVEL and node.tag != '#root':
            # inline element reached outside a text block: handled by run_units of its parent
            return
        run_units(node)

    walk(root)
    out.sort()
    return out


def tag_skeleton(fragment):
    """Tags of a fragment with attributes, translatable attribute values blanked; sorted, since
    English word order may move inline tags around."""
    tags = []
    for m in re.finditer(r'<(/?)([a-zA-Z][\w-]*)([^>]*)>', fragment):
        attrs = re.sub(r'\s(' + '|'.join(TRANSLATABLE_ATTRS) + r')\s*=\s*("[^"]*"|\'[^\']*\')', r' \1=""', m.group(3))
        tags.append(m.group(1) + m.group(2).lower() + re.sub(r'\s+', ' ', attrs).strip())
    return sorted(tags)


ID_TOKEN = re.compile(r'\b(?:CHK|SC|TB|REQ|SUP|LIF|OBS|ISO|CVE|CWE|GHSA)-[\w.-]+|https?://[^\s가-힣]+|q-\d+(?:-\d+)+', re.ASCII)
ALLOWED_HANGUL = re.compile(r'\((?:[^()]*[가-힣][^()]*)\)')  # original Korean names kept in parentheses


def check_unit(ko, en, kind):
    """Problems with one translated unit ([] when it is fine)."""
    problems = []
    if kind in ('html', 'code') and tag_skeleton(ko) != tag_skeleton(en):
        problems.append('markup changed')
    leftover = HANGUL.findall(ALLOWED_HANGUL.sub('', re.sub(r'<[^>]*>', '', en)))
    if kind != 'code' and leftover:
        problems.append('Korean left: ' + ''.join(leftover[:20]))
    for token in set(ID_TOKEN.findall(re.sub(r'<[^>]*>', ' ', ko))):
        if token.rstrip('.,);') not in en:
            problems.append('id/url lost: ' + token)
    return problems


def strip_text(fragment):
    """Plain text the reader keeps next to each page's HTML (used by search)."""
    return re.sub(r'\s+', ' ', htmlmod.unescape(re.sub(r'<[^>]+>', ' ', fragment))).strip()


def apply(source, tm, kinds=('html', 'code', 'attr')):
    """Source with every unit that has a translation replaced. Returns (text, missing_units)."""
    pieces, last, missing = [], 0, []
    for start, end, kind in units(source):
        if kind not in kinds:
            continue
        ko = source[start:end]
        en = tm.get(ko)
        if en is None:
            missing.append(ko)
            continue
        pieces.append(source[last:start])
        pieces.append(en)
        last = end
    pieces.append(source[last:])
    return ''.join(pieces), missing


# ---------------------------------------------------------------- FRAMEWORK_DATA helpers
MARKER = 'const FRAMEWORK_DATA='


def enc(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')


def split_page(page):
    start = page.index(MARKER) + len(MARKER)
    data, end = json.JSONDecoder().raw_decode(page, start)
    assert enc(data) == page[start:end], 'FRAMEWORK_DATA encoding is not reproducible'
    return page[:start], data, page[end:]


# Keys whose string values are identifiers (file names, anchors, ids), never prose.
ID_KEYS = {'doc', 'anchor', 'id', 'view', 'file', 'href', 'url', 'icon', 'key', 'source', 'target', 'page',
           'checkId', 'check', 'kind', 'mode', 'engine', 'field_id', 'aliases', 'refs', 'related_checks'}


def looks_like_id(value):
    return bool(re.fullmatch(r'[\w.\-/#]+\.(?:md|json|html|xlsx|zip|png|svg|pdf)(?:#[\w.\-]+)?', value)) or \
        bool(re.fullmatch(r'[\w\-.]+', value) and not re.search(r'\s', value) and '-' in value and HANGUL.search(value) and len(value) > 20)


def walk_strings(obj, path=()):
    """Yield (path, value) for prose strings inside a JSON value (identifier keys skipped)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            # identifier keys hold names and links; a sentence under one (readerCheckOverview[*].target) is prose,
            # and an object under one (a "source" record) is walked like any other
            if k in ID_KEYS and isinstance(v, str) and not re.search(r'\s', v.strip()):
                continue
            yield from walk_strings(v, path + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, path + (i,))
    elif isinstance(obj, str) and HANGUL.search(obj) and not looks_like_id(obj):
        yield path, obj


def string_units(value):
    """Units of one JSON string: HTML fragments are split like pages, plain text is one unit."""
    if re.search(r'<[a-zA-Z][^>]*>', value):
        return [(value[s:e], k) for s, e, k in units(value)]
    return [(value.strip(), 'text')] if value.strip() else []


def translate_string(value, tm):
    if re.search(r'<[a-zA-Z][^>]*>', value):
        return apply(value, tm)
    ko = value.strip()
    if ko in tm:
        return value.replace(ko, tm[ko]), []
    return value, [ko]


def set_path(obj, path, value):
    for key in path[:-1]:
        obj = obj[key]
    obj[path[-1]] = value
