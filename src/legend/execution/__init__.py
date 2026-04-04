"""Execution plan generation and execution for Legend queries.

This module provides structured execution plans (similar to Legend Engine)
that sit between the logical query (TdsFrame) and physical execution.
Plans can be inspected, serialized, and executed.
"""

from legend.execution.plan import (
    ConstantNode,
    ExecutionNode,
    ExecutionPlan,
    FilterNode,
    ProjectionNode,
    ResultColumn,
    SequenceNode,
    SQLExecutionNode,
)

__all__ = [
    "ConstantNode",
    "ExecutionNode",
    "ExecutionPlan",
    "FilterNode",
    "ProjectionNode",
    "ResultColumn",
    "SequenceNode",
    "SQLExecutionNode",
]
