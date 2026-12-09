"""Facts that AST rewrite passes pass to later stages (type inference). They are not attached to AST nodes as Python attributes (see passes.py for the pass list)."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field


@dataclass
class PassFacts:
    nt_fields: dict[str, list[str]] = field(default_factory=dict)  # namedtuple-generated class name -> field names

    generic_container_hints: dict[int, ast.expr] = field(default_factory=dict)
