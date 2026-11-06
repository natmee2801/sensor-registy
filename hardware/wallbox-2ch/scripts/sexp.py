"""Minimal S-expression reader/writer for KiCad files.

Atoms are kept as raw tokens: quoted strings keep their quotes, so writing
back is lossless. Use `s(tok)` to unquote.
"""
import re

_TOKEN = re.compile(r'\s*(?:(\()|(\))|("(?:[^"\\]|\\.)*")|([^\s()"]+))', re.S)


def parse(text):
    stack, cur = [], []
    pos, n = 0, len(text)
    while pos < n:
        m = _TOKEN.match(text, pos)
        if not m:
            if text[pos:].strip() == "":
                break
            raise ValueError(f"bad token at {pos}: {text[pos:pos + 30]!r}")
        pos = m.end()
        lp, rp, qs, atom = m.groups()
        if lp:
            stack.append(cur)
            cur = []
        elif rp:
            done = cur
            cur = stack.pop()
            cur.append(done)
        else:
            cur.append(qs if qs is not None else atom)
    assert not stack, "unbalanced parens"
    return cur[0] if len(cur) == 1 else cur


def s(tok):
    """Unquote a string atom."""
    if isinstance(tok, str) and tok.startswith('"'):
        return tok[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return tok


def q(text):
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def dump(node, indent=0):
    if not isinstance(node, list):
        return str(node)
    if all(not isinstance(x, list) for x in node):
        return "(" + " ".join(str(x) for x in node) + ")"
    pad = "\t" * (indent + 1)
    head = [x for x in node if not isinstance(x, list)]
    out = "(" + " ".join(str(x) for x in head)
    for x in node:
        if isinstance(x, list):
            out += "\n" + pad + dump(x, indent + 1)
    return out + "\n" + "\t" * indent + ")"


def find(node, key):
    """Children lists whose head is `key`."""
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def first(node, key):
    r = find(node, key)
    return r[0] if r else None
