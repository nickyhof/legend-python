"""Execution plan model for Legend queries.

Mirrors Legend Engine's execution plan structure: a tree of typed nodes
that describe *how* to execute a query, separating planning from execution.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ResultColumn:
    """A column in the result set of an execution node."""

    name: str
    type: str  # SQL type, e.g. "VARCHAR", "INTEGER"

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "type": self.type}

    @staticmethod
    def from_dict(d: dict[str, Any]) -> ResultColumn:
        return ResultColumn(name=d["name"], type=d["type"])


@dataclass
class ExecutionNode:
    """Base class for all execution plan nodes."""

    node_type: str
    children: list[ExecutionNode] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {"node_type": self.node_type}
        if self.children:
            result["children"] = [c.to_dict() for c in self.children]
        return result

    @staticmethod
    def from_dict(d: dict[str, Any]) -> ExecutionNode:
        """Deserialize a node from a dict, dispatching to the correct subclass."""
        node_type = d["node_type"]
        children = [ExecutionNode.from_dict(c) for c in d.get("children", [])]

        if node_type == "sql":
            return SQLExecutionNode(
                node_type=node_type,
                children=children,
                sql_query=d.get("sql_query", ""),
                connection_info=d.get("connection_info", ""),
                result_columns=[ResultColumn.from_dict(rc) for rc in d.get("result_columns", [])],
            )
        elif node_type == "filter":
            return FilterNode(
                node_type=node_type,
                children=children,
                predicate_description=d.get("predicate_description", ""),
            )
        elif node_type == "projection":
            return ProjectionNode(
                node_type=node_type,
                children=children,
                columns=d.get("columns", []),
            )
        elif node_type == "sequence":
            return SequenceNode(node_type=node_type, children=children)
        elif node_type == "constant":
            return ConstantNode(
                node_type=node_type,
                children=children,
                values=d.get("values", []),
            )
        else:
            return ExecutionNode(node_type=node_type, children=children)


@dataclass
class SQLExecutionNode(ExecutionNode):
    """Executes a SQL query against a relational store."""

    sql_query: str = ""
    connection_info: str = ""
    result_columns: list[ResultColumn] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        result = super().to_dict()
        result["sql_query"] = self.sql_query
        if self.connection_info:
            result["connection_info"] = self.connection_info
        result["result_columns"] = [rc.to_dict() for rc in self.result_columns]
        return result


@dataclass
class FilterNode(ExecutionNode):
    """Represents an in-memory filter step (for post-SQL processing)."""

    predicate_description: str = ""

    def to_dict(self) -> dict[str, Any]:
        result = super().to_dict()
        if self.predicate_description:
            result["predicate_description"] = self.predicate_description
        return result


@dataclass
class ProjectionNode(ExecutionNode):
    """Column selection/projection."""

    columns: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        result = super().to_dict()
        if self.columns:
            result["columns"] = list(self.columns)
        return result


@dataclass
class SequenceNode(ExecutionNode):
    """Executes children in sequence."""

    pass


@dataclass
class ConstantNode(ExecutionNode):
    """Returns a constant value."""

    values: list[Any] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        result = super().to_dict()
        if self.values:
            result["values"] = list(self.values)
        return result


@dataclass
class ExecutionPlan:
    """A complete execution plan: a tree of nodes describing how to run a query.

    Similar to Legend Engine's ``ExecutionPlan`` which separates query planning
    from execution, enabling plan inspection, caching, and serialization.
    """

    root_node: ExecutionNode
    template_functions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        result: dict[str, Any] = {
            "_type": "executionPlan",
            "rootExecutionNode": self.root_node.to_dict(),
        }
        if self.template_functions:
            result["templateFunctions"] = list(self.template_functions)
        return result

    @staticmethod
    def from_dict(d: dict[str, Any]) -> ExecutionPlan:
        """Deserialize an ExecutionPlan from a dict."""
        root = ExecutionNode.from_dict(d["rootExecutionNode"])
        template_functions = d.get("templateFunctions", [])
        return ExecutionPlan(root_node=root, template_functions=template_functions)

    def describe(self) -> str:
        """Return a human-readable tree description of the plan."""
        lines: list[str] = ["ExecutionPlan"]
        _describe_node(self.root_node, lines, prefix="", is_last=True)
        return "\n".join(lines)


def _describe_node(node: ExecutionNode, lines: list[str], prefix: str, is_last: bool) -> None:
    """Recursively build a tree description of a node."""
    connector = "\u2514\u2500\u2500 " if is_last else "\u251c\u2500\u2500 "

    if isinstance(node, SQLExecutionNode):
        conn_label = f" [{node.connection_info}]" if node.connection_info else ""
        lines.append(f"{prefix}{connector}SQL{conn_label}")
        child_prefix = prefix + ("    " if is_last else "\u2502   ")
        lines.append(f"{child_prefix}{node.sql_query}")
        if node.result_columns:
            col_desc = ", ".join(f"{rc.name} ({rc.type})" for rc in node.result_columns)
            lines.append(f"{child_prefix}Columns: {col_desc}")
    elif isinstance(node, FilterNode):
        desc = f" ({node.predicate_description})" if node.predicate_description else ""
        lines.append(f"{prefix}{connector}Filter{desc}")
    elif isinstance(node, ProjectionNode):
        col_str = ", ".join(node.columns) if node.columns else ""
        lines.append(f"{prefix}{connector}Projection [{col_str}]")
    elif isinstance(node, SequenceNode):
        lines.append(f"{prefix}{connector}Sequence")
    elif isinstance(node, ConstantNode):
        lines.append(f"{prefix}{connector}Constant {node.values}")
    else:
        lines.append(f"{prefix}{connector}{node.node_type}")

    child_prefix = prefix + ("    " if is_last else "\u2502   ")
    for i, child in enumerate(node.children):
        _describe_node(child, lines, child_prefix, i == len(node.children) - 1)
