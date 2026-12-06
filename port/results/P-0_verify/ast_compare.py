"""Count definitions of ttnn_vggt_omega.py that are AST-identical to tt-vggt @51e97e7 ttnn_vggt_fused.py.

Usage: python ast_compare.py <ttnn_vggt_fused.py @51e97e7> <ttnn_vggt_omega.py>
The original's source has every `ft.` (the fused_tables alias) renamed to `tables.` before parsing,
so a definition that differs only by that alias counts as identical.  Classes are matched by name
(the class TtVggt in the original corresponds to TtVggtOmega in the port).  Definitions are keyed
by qualified name ("Class.method", "Class.method.inner").  A class counts as identical only if its
whole body is identical; a method is compared on its own.
Three counts are printed:
  A: functions and methods only (module-level functions + methods of classes), nested excluded
  B: A + nested functions (functions defined inside functions)
  C: B + class definitions themselves
Docstrings are part of the AST, so a changed docstring makes a definition "changed".
"""
import ast
import re
import sys

CLASS_MAP = {"TtVggt": "TtVggtOmega"}


def defs(tree):
    out = {}

    def walk(node, prefix, inside_func):
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                q = prefix + ch.name
                out[q] = ("nested" if inside_func else "func", ch)
                walk(ch, q + ".", True)
            elif isinstance(ch, ast.ClassDef):
                name = CLASS_MAP.get(ch.name, ch.name)
                q = prefix + name
                out[q] = ("class", ch)
                walk(ch, q + ".", inside_func)
    walk(tree, "", False)
    return out


def dump(node):
    n = ast.parse(ast.unparse(node))  # normalise
    for sub in ast.walk(n):
        if isinstance(sub, ast.ClassDef) and sub.name in CLASS_MAP:
            sub.name = CLASS_MAP[sub.name]
    return ast.dump(n, include_attributes=False)


orig_src = re.sub(r"\bft\.", "tables.", open(sys.argv[1]).read())
port_src = open(sys.argv[2]).read()
o, p = defs(ast.parse(orig_src)), defs(ast.parse(port_src))
rows = []
for q, (kind, node) in p.items():
    if q not in o:
        rows.append((kind, q, "new"))
    else:
        rows.append((kind, q, "identical" if dump(node) == dump(o[q][1]) else "changed"))
for q, (kind, _) in o.items():
    if q not in p:
        rows.append((kind, q, "removed"))
for kind, q, st in sorted(rows, key=lambda r: (r[2], r[1])):
    print(f"{st:10s} {kind:7s} {q}")


def count(kinds):
    sel = [r for r in rows if r[0] in kinds]
    return {s: sum(1 for r in sel if r[2] == s) for s in ("identical", "changed", "new", "removed")}


print()
print("A functions+methods (nested excluded):", count({"func"}))
print("B A + nested functions:               ", count({"func", "nested"}))
print("C B + classes:                        ", count({"func", "nested", "class"}))
