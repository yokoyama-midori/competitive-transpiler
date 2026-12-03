"""構文木の書き換えのパスが、あとの処理（型推論）へ渡す情報。構文木のノードに、Python の属性を付けて渡さない（パスの一覧は passes.py）。"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field


@dataclass
class PassFacts:
    nt_fields: dict[str, list[str]] = field(default_factory=dict)  # 名前つきタプルから作ったクラス名 -> フィールド名の並び

    generic_container_hints: dict[int, ast.expr] = field(default_factory=dict)
