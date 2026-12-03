"""Lower calls of built-in parameterized containers with statically known type arguments."""

import ast

from .passes_facts import PassFacts
from .scopes import bound_names


def lower_generic_container_calls(tree: ast.Module, facts: PassFacts) -> ast.Module:
    bound = bound_names(tree, imports=True)
    classes: dict[str, list[ast.ClassDef]] = {}
    parents = {id(child): parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            classes.setdefault(node.name, []).append(node)

    def visible_class(name: str, call: ast.Call) -> bool:
        found = classes.get(name, [])
        if len(found) != 1 or found[0].lineno >= call.lineno:
            return False
        owner = parents.get(id(found[0]))
        while owner is not None and not isinstance(owner, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            owner = parents.get(id(owner))
        if isinstance(owner, ast.ClassDef):
            return False
        ancestor = parents.get(id(call))
        while ancestor is not None and ancestor is not owner:
            ancestor = parents.get(id(ancestor))
        return ancestor is owner and not any(
            isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, (ast.Store, ast.Del))
            or isinstance(n, ast.arg) and n.arg == name for n in ast.walk(tree))
    primitive = {'int', 'str', 'float', 'bool', 'bytes', 'object'}
    containers = {'list', 'set', 'dict', 'tuple', 'frozenset'}

    def safe_type(node: ast.AST, call: ast.Call) -> bool:
        if isinstance(node, ast.Name):
            if node.id in primitive | containers:
                return node.id not in bound
            return visible_class(node.id, call)
        if isinstance(node, ast.Constant):
            return node.value is None or node.value is Ellipsis
        if isinstance(node, ast.Tuple):
            return all(safe_type(x, call) for x in node.elts)
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
            return node.value.id in containers and node.value.id not in bound and safe_type(node.slice, call)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            return all(isinstance(x, ast.Name) and x.id in primitive and x.id not in bound
                       for x in (node.left, node.right))
        return False

    def generic(call: ast.AST):
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Subscript):
            return None
        sub = call.func
        if not isinstance(sub.value, ast.Name) or sub.value.id not in containers or sub.value.id in bound:
            return None
        return sub if safe_type(sub.slice, call) else None

    class Lower(ast.NodeTransformer):
        def visit_Assign(self, node: ast.Assign):
            hint = generic(node.value)
            if hint is not None:
                facts.generic_container_hints[id(node)] = hint
            return self.generic_visit(node)

        def visit_Call(self, node: ast.Call):
            hint = generic(node)
            node = self.generic_visit(node)
            if hint is not None:
                node.func = hint.value
            return node

    return Lower().visit(tree)
