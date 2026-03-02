"""
Tree-sitter based parsing engine.

Uses ONLY precompiled wheels (tree-sitter-python, tree-sitter-typescript).
If C compilation is attempted, the import itself will fail on Render.

The engine walks the CST once, extracts structural primitives, and
immediately discards the tree — no full AST is ever retained.
"""

from __future__ import annotations

import logging
from typing import Sequence

import tree_sitter_python as tspython
import tree_sitter_typescript as tstypescript
from tree_sitter import Language, Parser, Node

from app.parsing.models import (
    CallInfo,
    ClassInfo,
    FunctionInfo,
    ImportInfo,
    ParseResult,
)

logger = logging.getLogger(__name__)

# ── Python decision-point node types ─────────────────────────────────
_PY_DECISION_TYPES = frozenset({
    "if_statement", "elif_clause", "for_statement", "while_statement",
    "except_clause", "with_statement", "assert_statement",
    "conditional_expression",  # ternary
})
_PY_LOGIC_OPS = frozenset({"and", "or"})

# ── TypeScript decision-point node types ─────────────────────────────
_TS_DECISION_TYPES = frozenset({
    "if_statement", "for_statement", "for_in_statement",
    "while_statement", "do_statement", "switch_case",
    "catch_clause", "ternary_expression",
})
_TS_LOGIC_OPS = frozenset({"&&", "||"})

# ── Operator node types (both languages) ────────────────────────────
_OPERATOR_TYPES = frozenset({
    "binary_operator", "unary_operator", "augmented_assignment",
    "assignment", "comparison_operator", "boolean_operator",
    "not_operator", "assignment_expression", "update_expression",
    "binary_expression", "unary_expression",
})

# ── Operand node types ──────────────────────────────────────────────
_OPERAND_TYPES = frozenset({
    "identifier", "integer", "float", "string", "true", "false",
    "none", "number", "template_string", "null", "undefined",
})


class ParserEngine:
    """Singleton-style engine for parsing Python and TypeScript files."""

    def __init__(self) -> None:
        self._py_language = Language(tspython.language())
        self._ts_language = Language(tstypescript.language_typescript())

        self._py_parser = Parser(self._py_language)
        self._ts_parser = Parser(self._ts_language)

    # ── Public API ───────────────────────────────────────────────────

    def parse(self, source: str, language: str) -> ParseResult:
        """Parse source code and extract structural primitives.

        Args:
            source: raw source code (UTF-8 string)
            language: "python" or "typescript"

        Returns:
            ParseResult with functions, classes, imports, etc.
            The tree-sitter Tree is discarded before returning.
        """
        if language == "python":
            parser = self._py_parser
            lang_key = "python"
        elif language == "typescript":
            parser = self._ts_parser
            lang_key = "typescript"
        else:
            return ParseResult(language=language)

        source_bytes = source.encode("utf-8")
        tree = parser.parse(source_bytes)

        try:
            result = self._extract(tree.root_node, source_bytes, lang_key)
            result.language = language
            result.total_lines = source.count("\n") + 1
            return result
        finally:
            # Explicitly discard the tree — no full AST retention
            del tree

    # ── Extraction ───────────────────────────────────────────────────

    def _extract(
        self, root: Node, source: bytes, lang: str
    ) -> ParseResult:
        functions: list[FunctionInfo] = []
        classes: list[ClassInfo] = []
        imports: list[ImportInfo] = []
        calls: list[CallInfo] = []
        top_operators: list[str] = []
        top_operands: list[str] = []

        self._walk(
            root, source, lang,
            functions, classes, imports, calls,
            top_operators, top_operands,
            depth=0, parent_class=None,
        )

        return ParseResult(
            functions=functions,
            classes=classes,
            imports=imports,
            calls=calls,
            top_level_operators=top_operators,
            top_level_operands=top_operands,
        )

    def _walk(
        self,
        node: Node,
        source: bytes,
        lang: str,
        functions: list[FunctionInfo],
        classes: list[ClassInfo],
        imports: list[ImportInfo],
        calls: list[CallInfo],
        top_operators: list[str],
        top_operands: list[str],
        depth: int,
        parent_class: str | None,
    ) -> None:
        """Iterative-style recursive walk over the CST."""
        ntype = node.type

        # ── Functions / Methods ──────────────────────────────────────
        if ntype in ("function_definition", "function_declaration",
                      "method_definition", "arrow_function"):
            fi = self._extract_function(node, source, lang, depth, parent_class)
            functions.append(fi)
            return  # children handled inside _extract_function

        # ── Classes ──────────────────────────────────────────────────
        if ntype in ("class_definition", "class_declaration"):
            ci = self._extract_class(
                node, source, lang, functions, imports, calls,
                top_operators, top_operands, depth,
            )
            classes.append(ci)
            return

        # ── Imports ──────────────────────────────────────────────────
        if ntype in ("import_statement", "import_from_statement",
                      "import_declaration"):
            imports.append(self._extract_import(node, source))

        # ── Call expressions ─────────────────────────────────────────
        if ntype in ("call", "call_expression"):
            name = self._call_name(node, source)
            if name:
                calls.append(CallInfo(name=name, line=node.start_point[0] + 1))

        # ── Operators / Operands (top-level only for Halstead) ──────
        if ntype in _OPERATOR_TYPES:
            text = self._text(node, source)
            if text:
                top_operators.append(text)
        elif ntype in _OPERAND_TYPES:
            text = self._text(node, source)
            if text:
                top_operands.append(text)

        # Recurse into children
        for child in node.children:
            self._walk(
                child, source, lang,
                functions, classes, imports, calls,
                top_operators, top_operands,
                depth + 1, parent_class,
            )

    # ── Function extraction ──────────────────────────────────────────

    def _extract_function(
        self, node: Node, source: bytes, lang: str,
        depth: int, parent_class: str | None,
    ) -> FunctionInfo:
        name = self._child_text(node, "name", source) or "<anonymous>"
        start = node.start_point[0] + 1
        end = node.end_point[0] + 1

        operators: list[str] = []
        operands: list[str] = []
        decision_points = 0
        max_nesting = 0
        fn_calls: list[str] = []

        decision_types = _PY_DECISION_TYPES if lang == "python" else _TS_DECISION_TYPES
        logic_ops = _PY_LOGIC_OPS if lang == "python" else _TS_LOGIC_OPS

        # Walk function body
        stack: list[tuple[Node, int]] = [(node, 0)]
        while stack:
            current, nest_level = stack.pop()
            max_nesting = max(max_nesting, nest_level)

            ct = current.type
            if ct in _OPERATOR_TYPES:
                text = self._text(current, source)
                if text:
                    operators.append(text)
            elif ct in _OPERAND_TYPES:
                text = self._text(current, source)
                if text:
                    operands.append(text)

            if ct in decision_types:
                decision_points += 1
            if ct == "boolean_operator" or ct == "binary_expression":
                op_text = self._text(current, source)
                if op_text in logic_ops:
                    decision_points += 1

            if ct in ("call", "call_expression"):
                cn = self._call_name(current, source)
                if cn:
                    fn_calls.append(cn)

            nest_delta = 1 if ct in decision_types else 0
            for child in current.children:
                stack.append((child, nest_level + nest_delta))

        is_method = parent_class is not None or node.type == "method_definition"

        return FunctionInfo(
            name=name,
            start_line=start,
            end_line=end,
            loc=end - start + 1,
            operators=operators,
            operands=operands,
            decision_points=decision_points,
            nesting_depth=max_nesting,
            calls=fn_calls,
            is_method=is_method,
            parent_class=parent_class,
        )

    # ── Class extraction ─────────────────────────────────────────────

    def _extract_class(
        self, node: Node, source: bytes, lang: str,
        functions: list[FunctionInfo],
        imports: list[ImportInfo],
        calls: list[CallInfo],
        top_operators: list[str],
        top_operands: list[str],
        depth: int,
    ) -> ClassInfo:
        name = self._child_text(node, "name", source) or "<anonymous>"
        start = node.start_point[0] + 1
        end = node.end_point[0] + 1
        methods: list[str] = []

        # Walk children to find methods
        for child in node.children:
            if child.type == "block" or child.type == "class_body":
                for member in child.children:
                    if member.type in (
                        "function_definition", "method_definition",
                        "function_declaration",
                    ):
                        fi = self._extract_function(
                            member, source, lang, depth + 1, name
                        )
                        functions.append(fi)
                        methods.append(fi.name)
                    else:
                        self._walk(
                            member, source, lang,
                            functions, [], imports, calls,
                            top_operators, top_operands,
                            depth + 1, name,
                        )

        return ClassInfo(name=name, start_line=start, end_line=end, methods=methods)

    # ── Import extraction ────────────────────────────────────────────

    def _extract_import(self, node: Node, source: bytes) -> ImportInfo:
        module = ""
        names: list[str] = []

        for child in node.children:
            if child.type in ("dotted_name", "module_name", "string"):
                module = self._text(child, source) or ""
            elif child.type in ("import_clause", "import_specifier"):
                t = self._text(child, source)
                if t:
                    names.append(t)

        if not module:
            module = self._text(node, source) or ""

        return ImportInfo(module=module, names=names, line=node.start_point[0] + 1)

    # ── Helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _text(node: Node, source: bytes) -> str | None:
        try:
            return source[node.start_byte:node.end_byte].decode("utf-8", errors="replace")
        except Exception:
            return None

    @staticmethod
    def _child_text(node: Node, field_name: str, source: bytes) -> str | None:
        child = node.child_by_field_name(field_name)
        if child is None:
            return None
        try:
            return source[child.start_byte:child.end_byte].decode("utf-8", errors="replace")
        except Exception:
            return None

    @staticmethod
    def _call_name(node: Node, source: bytes) -> str | None:
        fn = node.child_by_field_name("function")
        if fn is None:
            # Fallback: first child
            if node.children:
                fn = node.children[0]
        if fn is None:
            return None
        try:
            return source[fn.start_byte:fn.end_byte].decode("utf-8", errors="replace")
        except Exception:
            return None


# ── Module-level singleton ───────────────────────────────────────────
_engine: ParserEngine | None = None


def get_parser_engine() -> ParserEngine:
    """Lazy-init singleton for the parser engine."""
    global _engine
    if _engine is None:
        _engine = ParserEngine()
    return _engine
