#!/usr/bin/env python3
from pathlib import Path
import ast, json, collections

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "dist" / "main.py"
OUT = ROOT / "analysis"

def target_names(node):
    if isinstance(node, ast.Assign):
        return [t.id for t in node.targets if isinstance(t, ast.Name)]
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return [node.target.id]
    return []

def main():
    src = SOURCE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    lines = src.splitlines(True)
    offsets=[0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))

    def chars(n):
        return offsets[getattr(n, "end_lineno", n.lineno)] - offsets[n.lineno-1]

    symbols=[]
    agent_defs=[]
    parent_links=[]
    for n in tree.body:
        name=None
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name=n.name
        else:
            ns=target_names(n)
            if ns:
                name=",".join(ns)
        symbols.append({
            "kind": type(n).__name__,
            "name": name,
            "line_start": n.lineno,
            "line_end": getattr(n, "end_lineno", n.lineno),
            "chars": chars(n),
        })
        if isinstance(n, ast.FunctionDef) and n.name == "agent":
            agent_defs.append(n.lineno)
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Name) and n.value.id == "agent":
            for name in target_names(n):
                parent_links.append({"name": name, "line": n.lineno})

    OUT.mkdir(exist_ok=True)
    (OUT/"top_level_symbols.json").write_text(json.dumps(symbols, indent=2), encoding="utf-8")
    (OUT/"wrapper_chain.json").write_text(json.dumps({
        "agent_definition_lines": agent_defs,
        "parent_captures": parent_links,
        "counts": {
            "top_level_nodes": len(tree.body),
            "functions": sum(isinstance(n, ast.FunctionDef) for n in tree.body),
            "classes": sum(isinstance(n, ast.ClassDef) for n in tree.body),
            "agent_definitions": len(agent_defs),
        }
    }, indent=2), encoding="utf-8")

    largest=sorted(symbols, key=lambda x: x["chars"], reverse=True)[:25]
    md=["# Generated repo map", "", f"- Top-level nodes: {len(tree.body)}",
        f"- Top-level functions: {sum(isinstance(n, ast.FunctionDef) for n in tree.body)}",
        f"- `agent()` definitions: {len(agent_defs)}", "",
        "## Largest top-level objects", "",
        "| Symbol | Kind | Lines | Characters |",
        "|---|---|---:|---:|"]
    for x in largest:
        md.append(f"| `{x['name'] or '(expression)'}` | {x['kind']} | {x['line_start']}-{x['line_end']} | {x['chars']:,} |")
    md += ["", "## Wrapper parent captures", ""]
    for p in parent_links:
        md.append(f"- line {p['line']}: `{p['name']} = agent`")
    (OUT/"GENERATED_REPO_MAP.md").write_text("\n".join(md)+"\n", encoding="utf-8")

if __name__ == "__main__":
    main()
