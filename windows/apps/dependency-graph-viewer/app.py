"""Dependency Graph Viewer — which module of a Python project imports which, its import cycles and packages."""
import core
from smallapps_win.spec import Input, Result, fail


def walk_note(stats, skipped: int) -> str:
    parts = []
    if stats.links:
        parts.append(f"{stats.links} link(s) or junction(s) not followed")
    if stats.unreadable:
        parts.append(f"{stats.unreadable} place(s) could not be read")
    if skipped:
        parts.append(f"{skipped} module(s) hidden by a package of the same name")
    return (" Also: " + "; ".join(parts) + ".") if parts else ""


def compute(v: dict) -> Result:
    view = v.get("view") or core.TABLE
    if view not in core.VIEWS:
        fail("Choose what to show.")
    root, g, stats, skipped = core.project(v.get("folder"))
    loops = core.cycles(g)
    links = sum(len(t) for t in g.edges.values())
    head = [("Modules", f"{len(g.modules):,}"), ("Links between them", f"{links:,}"),
            ("Third-party packages", str(len(g.external["third"]))), ("Import cycles", str(len(loops)))]
    extra = walk_note(stats, skipped)
    if view == core.TABLE:
        users = {m: 0 for m in g.modules}
        for a, ts in g.edges.items():
            for b in ts:
                users[b] += 1
        third_by = {}
        for top, mods in g.external["third"].items():
            for m in mods:
                third_by.setdefault(m, []).append(top)
        rows = [[m, str(g.modules[m].path.relative_to(root)), g.modules[m].lines,
                 ", ".join(f"{t}{'' if k == 'top' else ' (' + k + ')'}" for t, k in sorted(g.edges[m].items())),
                 users[m], ", ".join(sorted(third_by.get(m, []))), g.modules[m].error]
                for m in sorted(g.modules)]
        if g.problems:
            head.append(("Problems", str(len(g.problems))))
        return Result(items=head, columns=["Module", "File", "Lines", "Imports (project)", "Imported by",
                                           "Third-party", "Problem"], rows=rows,
                      text="\n".join(f"{a}: {b} - {c}" for a, b, c in g.problems) or None,
                      note="(lazy) = imported inside a function; (typing) = only under if TYPE_CHECKING." + extra)
    if view == core.CYCLES:
        rows = [[i + 1, len(c) - 1, " \u2192 ".join(c)] for i, c in enumerate(loops)]
        return Result(items=head, columns=["#", "Modules", "Loop"], rows=rows,
                      note=("Each loop is a set of modules that import each other when they load; one of them may "
                            "see the other half-made. Move the shared part to a new module, or import inside a "
                            "function." if loops else "No import cycles at module level.")
                           + " Imports inside functions and under if TYPE_CHECKING are not counted." + extra)
    if view == core.THIRD:
        rows = [[top, core.PIP_NAMES.get(top, ""), len(mods), ", ".join(sorted(mods)[:12]) + (" ..." if len(mods) > 12 else "")]
                for top, mods in sorted(g.external["third"].items(), key=lambda kv: (-len(kv[1]), kv[0].casefold()))]
        req = "\n".join(sorted({core.PIP_NAMES.get(t, t) for t in g.external["third"]}, key=str.casefold))
        return Result(items=head + [("Standard library modules used", str(len(g.external["stdlib"])))],
                      columns=["Import name", "pip name (if different)", "Used by", "Modules"], rows=rows,
                      text=(req + "\n") if req else None,
                      note="The text box is a first draft of requirements.txt. Import names usually match the pip "
                           "name; known exceptions are filled in, others should be checked on pypi.org." + extra)
    if view == core.FOCUS:
        m = core.find_module(g, v.get("module"))
        needs, needed_by = core.reach(g, m), core.reach(g, m, reverse=True)
        rows = [["needs", t, d, "direct" if d == 1 else f"through {d - 1} other(s)"] for t, d in sorted(needs.items(), key=lambda x: (x[1], x[0]))]
        rows += [["needed by", t, d, "direct" if d == 1 else f"through {d - 1} other(s)"] for t, d in sorted(needed_by.items(), key=lambda x: (x[1], x[0]))]
        in_loop = next((c for c in loops if m in c), None)
        return Result(items=[("Module", m), ("It needs (all levels)", str(len(needs))),
                             ("Needed by (all levels)", str(len(needed_by))),
                             ("In an import cycle", " \u2192 ".join(in_loop) if in_loop else "no")],
                      columns=["Direction", "Module", "Steps", "How"], rows=rows,
                      note="\"Needed by\" is what may break when this module changes." + extra)
    fmt = v.get("format") or core.DOT
    if fmt not in (core.DOT, core.MERMAID):
        fail("Choose the graph format.")
    text = core.graph_text(g, fmt, bool(v.get("external")))
    items = head + [("Format", fmt)]
    if str(v.get("save_to") or "").strip() or v.get("save"):
        out = core.save_text(text, v.get("save_to"), fmt, root)
        items.append(("Saved", str(out)))
    return Result(items=items, text=text,
                  note=("Paste DOT into a Graphviz viewer (or run: dot -Tsvg file.dot -o graph.svg). "
                        if fmt == core.DOT else "Paste Mermaid into a Markdown file or mermaid.live. ")
                       + "Dashed arrows are imports inside functions or for type checking only." + extra)


SPEC = {
    "slug": "dependency-graph-viewer",
    "name": "Dependency Graph Viewer",
    "tagline": "Python import graph of a project",
    "button": "Show",
    "inputs": [
        Input("folder", "Project folder", "folder", help="The folder with your .py files. .venv, build, dist and "
                                                         "node_modules are skipped"),
        Input("view", "Show", "select", value=core.TABLE, options=core.VIEWS),
        Input("module", "Module (for \"what one module needs\")", help="e.g. shop.billing, or billing.py"),
        Input("format", "Graph format", "select", value=core.DOT, options=[core.DOT, core.MERMAID]),
        Input("external", "Show third-party packages in the graph", "check", value=False),
        Input("save", "Save the graph as a file", "check", value=False),
        Input("save_to", "Save graph to (optional)", "savefile",
              filetypes=[("Graphviz", "*.dot"), ("Mermaid", "*.mmd"), ("All files", "*.*")],
              help="Empty = a new file in the project folder. An existing file is never replaced"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
