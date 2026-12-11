"""String literals in JavaScript source, with offsets (for translating UI strings in code).

    python3 i18n/jslits.py FILE.html    lists Korean literals found in the <script> blocks

A small scanner, not a parser: it separates strings, template literals (with nested ${...}),
comments and regular expression literals well enough for the site's minified scripts.
"""
import re
import sys

HANGUL = re.compile(r'[가-힣]')
REGEX_BEFORE = set('(,=:[!&|?{};+-*%<>~^')
REGEX_KEYWORDS = {'return', 'typeof', 'case', 'do', 'else', 'in', 'of', 'new', 'delete', 'void', 'throw',
                  'instanceof', 'yield', 'await'}


def literals(code):
    """[(start, end, text)] of every string and template literal; text includes the quotes."""
    out = []
    i, n = 0, len(code)
    last = ''          # last significant character
    last_word = ''     # last identifier, to tell `return /re/` from `a / b`
    while i < n:
        c = code[i]
        if c in ' \t\r\n':
            i += 1
            continue
        if c == '/' and i + 1 < n and code[i + 1] == '/':
            j = code.find('\n', i)
            i = n if j < 0 else j
            continue
        if c == '/' and i + 1 < n and code[i + 1] == '*':
            j = code.find('*/', i + 2)
            i = n if j < 0 else j + 2
            continue
        if c in '\'"':
            j = i + 1
            while j < n and code[j] != c:
                if code[j] == '\\':
                    j += 1
                elif code[j] == '\n':
                    break
                j += 1
            out.append((i, j + 1, code[i:j + 1]))
            i, last, last_word = j + 1, 'str', ''
            continue
        if c == '`':
            j = _template_end(code, i, out)
            out.append((i, j, code[i:j]))
            i, last, last_word = j, 'str', ''
            continue
        if c == '/' and (last == '' or last in REGEX_BEFORE or last_word in REGEX_KEYWORDS):
            j, in_class = i + 1, False
            while j < n:
                ch = code[j]
                if ch == '\\':
                    j += 2
                    continue
                if ch == '[':
                    in_class = True
                elif ch == ']':
                    in_class = False
                elif ch == '/' and not in_class:
                    break
                elif ch == '\n':
                    break
                j += 1
            j += 1
            while j < n and code[j].isalpha():
                j += 1
            i, last, last_word = j, 'regex', ''
            continue
        if c.isalnum() or c in '_$':
            j = i
            while j < n and (code[j].isalnum() or code[j] in '_$'):
                j += 1
            last_word, last = code[i:j], 'word'
            i = j
            continue
        last, last_word = c, ''
        i += 1
    return out


def _template_end(code, i, out):
    """End offset of the template literal starting at i; literals inside ${...} are added to out."""
    j, n = i + 1, len(code)
    while j < n:
        ch = code[j]
        if ch == '\\':
            j += 2
            continue
        if ch == '`':
            return j + 1
        if ch == '$' and j + 1 < n and code[j + 1] == '{':
            depth, k = 1, j + 2
            while k < n and depth:
                if code[k] in '\'"`':
                    sub = literals(code[k:k + _scan_len(code, k)])
                    for s, e, t in sub:
                        out.append((k + s, k + e, t))
                    k += _scan_len(code, k)
                    continue
                if code[k] == '{':
                    depth += 1
                elif code[k] == '}':
                    depth -= 1
                k += 1
            j = k
            continue
        j += 1
    return n


def _scan_len(code, k):
    """Length of the string or template literal at k."""
    q = code[k]
    if q == '`':
        return _template_end(code, k, []) - k
    j = k + 1
    while j < len(code) and code[j] != q:
        if code[j] == '\\':
            j += 1
        j += 1
    return j + 1 - k


def text_ranges(code, start, end):
    """Text ranges of one literal, without its quotes and without the ${...} parts of a template."""
    if code[start] != '`':
        return [(start + 1, end - 1)]
    out, a, j = [], start + 1, start + 1
    while j < end - 1:
        ch = code[j]
        if ch == '\\':
            j += 2
            continue
        if ch == '$' and code[j + 1:j + 2] == '{':
            out.append((a, j))
            depth, k = 1, j + 2
            while k < end and depth:
                if code[k] in '\'"`':
                    k += _scan_len(code, k)
                    continue
                depth += code[k] == '{'
                depth -= code[k] == '}'
                k += 1
            a = j = k
            continue
        j += 1
    out.append((a, end - 1))
    return [(x, y) for x, y in out if y > x]


def script_blocks(html):
    return [(m.start(1), m.end(1)) for m in re.finditer(r'<script(?![^>]*type="application/json")[^>]*>(.*?)</script>',
                                                        html, flags=re.S)]


def korean_literals(html):
    """[(start, end, literal)] of Korean literals in every executable <script> block of an HTML page."""
    found = []
    for s, e in script_blocks(html):
        for a, b, t in literals(html[s:e]):
            if HANGUL.search(t):
                found.append((s + a, s + b, t))
    return found


if __name__ == '__main__':
    page = open(sys.argv[1], encoding='utf-8').read()
    lits = korean_literals(page)
    print(f'{len(lits)} Korean literals, {len({t for _, _, t in lits})} unique')
    for s, e, t in lits[:40]:
        print(s, t[:100].replace('\n', ' '))
