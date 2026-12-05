"""Lower type-only collections.abc imports to the existing typing support."""

from __future__ import annotations

import ast
import collections.abc


def lower_collections_abc_annotations(tree: ast.Module) -> ast.Module:
    annotation_nodes: set[int] = set()
    for node in ast.walk(tree):
        annotations = []
        if isinstance(node, ast.arg) and node.annotation is not None:
            annotations.append(node.annotation)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns is not None:
            annotations.append(node.returns)
        elif isinstance(node, ast.AnnAssign):
            annotations.append(node.annotation)
        for annotation in annotations:
            annotation_nodes.update(id(n) for n in ast.walk(annotation))
    runtime_names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)
                     and isinstance(n.ctx, ast.Load) and id(n) not in annotation_nodes}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == "collections.abc":
            if all(a.name in collections.abc.__all__
                   and (a.asname or a.name) not in runtime_names for a in node.names):
                node.module = "typing"
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "collections.abc":
                    if alias.asname is None:
                        alias.name = "collections"
                    elif alias.asname not in runtime_names:
                        alias.name = "typing"
    return tree
