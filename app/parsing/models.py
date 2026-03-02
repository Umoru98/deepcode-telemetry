"""
Lightweight dataclasses for parse results.
These carry only the structural primitives — no full AST retention.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ImportInfo:
    module: str
    names: list[str] = field(default_factory=list)
    line: int = 0


@dataclass(frozen=True)
class CallInfo:
    name: str
    line: int = 0


@dataclass
class FunctionInfo:
    name: str
    start_line: int
    end_line: int
    loc: int = 0
    operators: list[str] = field(default_factory=list)
    operands: list[str] = field(default_factory=list)
    decision_points: int = 0
    nesting_depth: int = 0
    calls: list[str] = field(default_factory=list)
    is_method: bool = False
    parent_class: str | None = None


@dataclass
class ClassInfo:
    name: str
    start_line: int
    end_line: int
    methods: list[str] = field(default_factory=list)


@dataclass
class ParseResult:
    """Aggregated structural primitives from a single file."""
    language: str = ""
    total_lines: int = 0
    functions: list[FunctionInfo] = field(default_factory=list)
    classes: list[ClassInfo] = field(default_factory=list)
    imports: list[ImportInfo] = field(default_factory=list)
    calls: list[CallInfo] = field(default_factory=list)
    top_level_operators: list[str] = field(default_factory=list)
    top_level_operands: list[str] = field(default_factory=list)
