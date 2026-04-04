"""Main entry point for the Pure tree-walking interpreter."""

from __future__ import annotations

from typing import Any

from legend.core.m3.graph import PureModel
from legend.core.m3.values import ValueSpecification
from legend.core.m4.core_instance import DynamicCoreInstance
from legend.interpreter.executor import Executor
from legend.interpreter.native_registry import NativeRegistry
from legend.interpreter.variable_context import VariableContext


class PureInterpreter:
    """High-level interpreter for evaluating Pure expressions against a compiled PureModel."""

    def __init__(self, model: PureModel) -> None:
        self._model = model
        self._registry = NativeRegistry()
        self._executor = Executor(model, self._registry)

    @property
    def model(self) -> PureModel:
        return self._model

    @property
    def registry(self) -> NativeRegistry:
        return self._registry

    def execute(self, function_path: str, args: list[Any] | None = None) -> Any:
        """Execute a named function from the model by its qualified path.

        Args:
            function_path: The fully qualified Pure function path
                (e.g. ``my::package::myFunction``).
            args: Optional positional arguments to pass to the function.

        Returns:
            The result of evaluating the function body.
        """
        funcs = self._model.get_functions(function_path)
        if not funcs:
            raise KeyError(f"Function not found: {function_path}")
        func = funcs[0]

        # Build argument bindings
        call_args = args or []
        bindings: dict[str, Any] = {}
        for i, param in enumerate(func.function_type.parameters):
            if i < len(call_args):
                bindings[param.name] = call_args[i]

        context = VariableContext(bindings=bindings)
        return self._executor.evaluate_sequence(func.expression_sequence, context)

    def evaluate_expression(
        self,
        expr: ValueSpecification,
        context: VariableContext | None = None,
    ) -> Any:
        """Evaluate a single ValueSpecification expression.

        Args:
            expr: The expression AST node to evaluate.
            context: Optional variable context; a fresh empty context is used
                if not provided.

        Returns:
            The result of evaluating the expression.
        """
        ctx = context if context is not None else VariableContext()
        return self._executor.evaluate(expr, ctx)

    def create_instance(
        self,
        class_path: str,
        property_values: dict[str, Any],
    ) -> DynamicCoreInstance:
        """Create a new DynamicCoreInstance of the given class with property values.

        After setting properties, all constraints (own and inherited) are
        evaluated.  If any constraint returns ``False``, a
        ``ConstraintViolationError`` is raised.

        Args:
            class_path: Fully qualified path to the Pure class.
            property_values: Mapping of property names to their values.

        Returns:
            A new ``DynamicCoreInstance`` with the given properties populated.

        Raises:
            ConstraintViolationError: If any constraint on the class is violated.
        """
        cls = self._model.get_class(class_path)
        instance = DynamicCoreInstance(name=None, classifier=cls)  # type: ignore[arg-type]  # Class used as M4 classifier
        for key, value in property_values.items():
            if isinstance(value, list):
                instance.set_key_values(key, value)
            else:
                instance.set_key_values(key, [value])
        # Validate constraints
        self._executor._validate_constraints(instance, cls)
        return instance
