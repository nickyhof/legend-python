"""Type inference for generic type parameters.

Provides :class:`TypeInferenceContext` which can bind type parameters to
concrete types, resolve generic types given those bindings, and infer
type arguments from usage patterns.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from legend.core.m3.generic_types import GenericType, TypeParameter

if TYPE_CHECKING:
    from legend.core.m3.values import LambdaFunction, VariableExpression


@dataclass
class TypeInferenceContext:
    """Tracks type-parameter bindings and provides resolution/inference.

    Usage::

        ctx = TypeInferenceContext()
        ctx.bind(tp_T, string_generic_type)
        resolved = ctx.resolve(generic_type_referencing_T)
    """

    _bindings: dict[str, GenericType] = field(default_factory=dict)

    # ------------------------------------------------------------------
    # Binding
    # ------------------------------------------------------------------

    def bind(self, type_param: TypeParameter, concrete_type: GenericType) -> None:
        """Bind a type parameter to a concrete :class:`GenericType`."""
        self._bindings[type_param.name] = concrete_type

    def get_binding(self, type_param: TypeParameter) -> GenericType | None:
        """Return the binding for *type_param*, or ``None``."""
        return self._bindings.get(type_param.name)

    @property
    def bindings(self) -> dict[str, GenericType]:
        """Return a copy of the current bindings."""
        return dict(self._bindings)

    def is_bound(self, type_param: TypeParameter) -> bool:
        return type_param.name in self._bindings

    # ------------------------------------------------------------------
    # Resolution
    # ------------------------------------------------------------------

    def resolve(self, gt: GenericType) -> GenericType:
        """Return a new :class:`GenericType` with all bound type parameters
        replaced by their concrete types.

        Unbound type parameters are left as-is.
        """
        # If this GenericType *is* a type-parameter reference, substitute.
        if gt.type_parameter is not None:
            bound = self._bindings.get(gt.type_parameter.name)
            if bound is not None:
                return bound
            return gt

        # Recursively resolve type arguments.
        if gt.type_arguments:
            new_args = [self.resolve(arg) for arg in gt.type_arguments]
            return GenericType(
                raw_type=gt.raw_type,
                type_arguments=new_args,
                multiplicities=list(gt.multiplicities),
            )

        return gt

    # ------------------------------------------------------------------
    # Lambda parameter inference
    # ------------------------------------------------------------------

    def infer_lambda_parameter_types(
        self,
        lambda_func: LambdaFunction,
        param_types: list[GenericType],
    ) -> None:
        """Infer types for untyped lambda parameters from *param_types*.

        For each lambda parameter whose ``generic_type`` is empty/unresolved,
        assign the corresponding entry from *param_types*.  Parameters that
        already have an explicit type annotation are left unchanged.

        This is used when a lambda is passed to a function whose signature
        specifies the expected parameter types (e.g. collection operations
        where the element type determines the lambda parameter type).
        """
        if lambda_func.function_type is None:
            return
        params: list[VariableExpression] = lambda_func.function_type.parameters
        for i, param in enumerate(params):
            if i >= len(param_types):
                break
            gt = param.generic_type
            if gt.raw_type is None and gt.type_parameter is None and not gt.type_arguments:
                param.generic_type = param_types[i]

    # ------------------------------------------------------------------
    # Inference
    # ------------------------------------------------------------------

    def infer(self, formal: GenericType, actual: GenericType) -> bool:
        """Try to infer type-parameter bindings by matching *formal* (which
        may contain type-parameter references) against *actual* (a concrete
        type).

        Returns ``True`` if inference succeeded (or there was nothing to
        infer), ``False`` if a conflict was detected (e.g. ``T`` was
        already bound to ``Integer`` but *actual* is ``String``).
        """
        # formal is a type-parameter reference -> bind or check.
        if formal.type_parameter is not None:
            tp = formal.type_parameter
            existing = self._bindings.get(tp.name)
            if existing is None:
                # Check upper bound if present.
                if tp.upper_bound is not None and actual.raw_type is not None:
                    bound_type = tp.upper_bound.raw_type
                    if bound_type is not None and not actual.raw_type.is_subtype_of(bound_type):
                        return False
                self._bindings[tp.name] = actual
                return True
            # Already bound — check compatibility.
            return _types_compatible(existing, actual)

        # Both are concrete types with the same raw_type -> recurse into
        # type arguments to infer nested parameters.
        if formal.raw_type is not None and actual.raw_type is not None:
            if formal.raw_type.path != actual.raw_type.path:
                return False
            if len(formal.type_arguments) != len(actual.type_arguments):
                return False
            for f_arg, a_arg in zip(formal.type_arguments, actual.type_arguments):
                if not self.infer(f_arg, a_arg):
                    return False
            return True

        # Unresolved or structurally different — nothing to infer.
        return True


def _types_compatible(a: GenericType, b: GenericType) -> bool:
    """Check if two GenericTypes are structurally the same."""
    if a.type_parameter is not None and b.type_parameter is not None:
        return a.type_parameter.name == b.type_parameter.name
    if a.raw_type is not None and b.raw_type is not None:
        if a.raw_type.path != b.raw_type.path:
            return False
        if len(a.type_arguments) != len(b.type_arguments):
            return False
        return all(_types_compatible(aa, ba) for aa, ba in zip(a.type_arguments, b.type_arguments))
    return a.raw_type is None and b.raw_type is None


def resolve_generic_type_with_arguments(
    cls_generic: GenericType,
    type_params: list[TypeParameter],
    type_arguments: list[GenericType],
) -> TypeInferenceContext:
    """Create a :class:`TypeInferenceContext` from explicit type arguments.

    Given a generic class reference like ``Pair<String, Integer>`` where the
    class has type parameters ``[K, V]``, this binds ``K -> String`` and
    ``V -> Integer``.
    """
    ctx = TypeInferenceContext()
    for tp, arg in zip(type_params, type_arguments):
        ctx.bind(tp, arg)
    return ctx
