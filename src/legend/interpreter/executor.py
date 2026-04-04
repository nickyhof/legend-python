"""Core tree-walking evaluator for Pure ValueSpecification trees."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from legend.core.m3.values import (
    Constraint,
    FunctionExpression,
    InstanceValue,
    LambdaFunction,
    SimpleFunctionExpression,
    ValueSpecification,
    VariableExpression,
)
from legend.core.m4.core_instance import DynamicCoreInstance
from legend.interpreter.errors import ConstraintViolationError
from legend.interpreter.native_registry import NativeRegistry
from legend.interpreter.variable_context import VariableContext

if TYPE_CHECKING:
    from legend.core.m3.functions import ConcreteFunctionDefinition
    from legend.core.m3.graph import PureModel
    from legend.core.m3.types import Class


# Function names that correspond to 'let' binding
_LET_NAMES = {"let", "letFunction", "meta::pure::functions::lang::let"}

# Function names that correspond to 'if' conditional
_IF_NAMES = {"if", "meta::pure::functions::lang::if"}

# Function names that correspond to 'match'
_MATCH_NAMES = {"match", "meta::pure::functions::lang::match"}

# Function names that correspond to 'new' (object instantiation)
_NEW_NAMES = {"new", "meta::pure::functions::lang::new"}

# Function names that correspond to 'copy' (object copy with overrides)
_COPY_NAMES = {"copy", "meta::pure::functions::lang::copy"}

# Function names that correspond to 'eval' (lambda evaluation)
_EVAL_NAMES = {"eval", "meta::pure::functions::lang::eval"}

# Function names that correspond to 'instanceOf' type checking
_INSTANCEOF_NAMES = {"instanceOf", "meta::pure::functions::lang::instanceOf", "meta::pure::functions::meta::instanceOf"}

# Meta functions that need model access
_META_MODEL_FUNCS = {
    "canResolveService",
    "meta::pure::functions::meta::canResolveService",
    "pathToElement",
    "meta::pure::functions::meta::pathToElement",
    "profile",
    "meta::pure::functions::meta::profile",
    "enumValues",
    "meta::pure::functions::meta::enumValues",
    "extractEnumValue",
    "meta::pure::functions::meta::extractEnumValue",
}

# Operators that take two numeric/comparable args
_COMPARISON_OPS = {"lessThan", "greaterThan", "lessThanEqual", "greaterThanEqual", "equal", "notEqual"}
_BOOLEAN_OPS = {"and", "or"}
_UNARY_BOOLEAN_OPS = {"not"}
_ARITHMETIC_OPS = {"plus", "minus", "times", "divide"}

# Pure type name -> Python type mapping for match expression type checking
_PURE_TYPE_TO_PYTHON: dict[str, type | tuple[type, ...]] = {
    "String": str,
    "Integer": int,
    "Float": float,
    "Decimal": float,
    "Boolean": bool,
    "Number": (int, float),
}


_NOT_HANDLED = object()  # sentinel for "this operator doesn't apply"


class Executor:
    """Tree-walking evaluator that dispatches on ValueSpecification subtypes."""

    def __init__(self, model: PureModel, registry: NativeRegistry) -> None:
        self._model = model
        self._registry = registry

    def evaluate(
        self,
        expr: ValueSpecification,
        context: VariableContext,
    ) -> Any:
        """Evaluate a single ValueSpecification node."""
        if isinstance(expr, InstanceValue):
            return self._eval_instance_value(expr, context)
        if isinstance(expr, VariableExpression):
            return self._eval_variable(expr, context)
        if isinstance(expr, (SimpleFunctionExpression, FunctionExpression)):
            return self._eval_function_expression(expr, context)
        raise TypeError(f"Unknown ValueSpecification type: {type(expr).__name__}")

    def evaluate_sequence(
        self,
        expressions: list[ValueSpecification],
        context: VariableContext,
    ) -> Any:
        """Evaluate an expression sequence, accumulating let bindings. Returns last result."""
        result: Any = None
        current_ctx = context
        for expr in expressions:
            # Check if this is a let expression - if so, we need to capture the binding
            if isinstance(expr, (SimpleFunctionExpression, FunctionExpression)):
                fname = expr.function_name
                if fname in _LET_NAMES:
                    result, current_ctx = self._eval_let(expr, current_ctx)
                    continue
            result = self.evaluate(expr, current_ctx)
        return result

    def _eval_instance_value(
        self,
        expr: InstanceValue,
        context: VariableContext,
    ) -> Any:
        """Evaluate an InstanceValue - return the literal value(s)."""
        values = expr.values
        if not values:
            return None
        # If any value is itself a ValueSpecification, evaluate it
        evaluated = []
        for v in values:
            if isinstance(v, ValueSpecification):
                evaluated.append(self.evaluate(v, context))
            elif isinstance(v, LambdaFunction):
                evaluated.append(self._wrap_lambda(v, context))
            else:
                evaluated.append(v)
        if len(evaluated) == 1:
            return evaluated[0]
        return evaluated

    def _eval_variable(
        self,
        expr: VariableExpression,
        context: VariableContext,
    ) -> Any:
        """Look up a variable in the current context."""
        return context.get(expr.name)

    def _eval_function_expression(
        self,
        expr: FunctionExpression,
        context: VariableContext,
    ) -> Any:
        """Evaluate a function call expression."""
        fname = expr.function_name

        # Special handling for 'let'
        if fname in _LET_NAMES:
            result, _ = self._eval_let(expr, context)
            return result

        # Special handling for 'if' (lazy branch evaluation)
        if fname in _IF_NAMES:
            return self._eval_if(expr, context)

        # Special handling for 'match' (pattern matching)
        if fname in _MATCH_NAMES:
            return self._eval_match(expr, context)

        # Special handling for 'new' (object instantiation)
        if fname in _NEW_NAMES:
            return self._eval_new(expr, context)

        # Special handling for 'copy' (object copy with property overrides)
        if fname in _COPY_NAMES:
            return self._eval_copy(expr, context)

        # Special handling for 'eval' (lambda application)
        if fname in _EVAL_NAMES:
            return self._eval_eval(expr, context)

        # Special handling for 'instanceOf'
        if fname in _INSTANCEOF_NAMES:
            return self._eval_instance_of(expr, context)

        # Check for property access on a DynamicCoreInstance
        if fname == "property":
            return self._eval_property_by_name(expr, context)
        if self._is_property_access(expr, context):
            return self._eval_property_access(expr, context)

        # Evaluate all arguments
        args = [self.evaluate(pv, context) for pv in expr.parameter_values]

        # Handle overloaded operators inline (Pure's + works on strings and numbers)
        if fname in _ARITHMETIC_OPS and args:
            result = self._eval_arithmetic_op(fname, args)
            if result is not _NOT_HANDLED:
                return result

        if fname in _COMPARISON_OPS and len(args) == 2:
            return self._eval_comparison_op(fname, args[0], args[1])

        if fname in _BOOLEAN_OPS and len(args) == 2:
            return self._eval_boolean_op(fname, args[0], args[1])

        if fname in _UNARY_BOOLEAN_OPS and len(args) == 1:
            return not args[0]

        # Try resolved function first (user-defined)
        if expr.resolved_function is not None:
            from legend.core.m3.functions import ConcreteFunctionDefinition

            if isinstance(expr.resolved_function, ConcreteFunctionDefinition):
                return self._call_user_function(expr.resolved_function, args)

        # Try native registry by qualified path patterns
        native_fn = self._resolve_native(fname)
        if native_fn is not None:
            # Meta functions that need model access get it injected
            if fname in _META_MODEL_FUNCS:
                return native_fn(self._model, *args)
            return native_fn(*args)

        # Try looking up as a user function in the model
        try:
            user_funcs = self._model.get_functions(fname)
            if user_funcs:
                return self._call_user_function(user_funcs[0], args)
        except KeyError:
            pass

        raise RuntimeError(f"Unknown function: {fname}")

    def _eval_let(
        self,
        expr: FunctionExpression,
        context: VariableContext,
    ) -> tuple[Any, VariableContext]:
        """Evaluate a let binding. Returns (value, new_context)."""
        params = expr.parameter_values
        if len(params) < 2:
            raise RuntimeError("let requires at least 2 arguments (name, value)")

        # First arg is the variable name (InstanceValue containing a string)
        name_val = self.evaluate(params[0], context)
        if not isinstance(name_val, str):
            raise RuntimeError(f"let variable name must be a string, got {type(name_val).__name__}")

        # Second arg is the value expression
        value = self.evaluate(params[1], context)

        new_ctx = context.with_binding(name_val, value)
        return value, new_ctx

    def _eval_if(
        self,
        expr: FunctionExpression,
        context: VariableContext,
    ) -> Any:
        """Evaluate if(condition, thenLambda, elseLambda) with lazy branches."""
        params = expr.parameter_values
        if len(params) < 3:
            raise RuntimeError("if requires 3 arguments (condition, then, else)")

        condition = self.evaluate(params[0], context)

        # The then/else branches are lambdas - evaluate the chosen one
        if condition:
            branch = params[1]
        else:
            branch = params[2]

        branch_val = self.evaluate(branch, context)
        # If the branch evaluated to a callable (wrapped lambda), invoke it
        if callable(branch_val):
            return branch_val()
        return branch_val

    def _eval_match(
        self,
        expr: FunctionExpression,
        context: VariableContext,
    ) -> Any:
        """Evaluate match(value, [lambdas]) — pattern matching by parameter type."""
        params = expr.parameter_values
        if len(params) < 2:
            raise RuntimeError("match requires 2 arguments (value, lambdas)")

        value = self.evaluate(params[0], context)

        # Second arg should be an InstanceValue containing a list of LambdaFunctions
        lambdas_arg = params[1]
        if isinstance(lambdas_arg, InstanceValue):
            candidates = lambdas_arg.values
        else:
            candidates = [self.evaluate(lambdas_arg, context)]

        for candidate in candidates:
            lf = candidate
            # Unwrap InstanceValue containing a LambdaFunction
            if isinstance(lf, InstanceValue) and lf.values and isinstance(lf.values[0], LambdaFunction):
                lf = lf.values[0]
            if isinstance(lf, LambdaFunction):
                if self._lambda_type_matches(lf, value):
                    fn = self._wrap_lambda(lf, context)
                    return fn(value)
            elif callable(lf):
                # Already wrapped lambda
                try:
                    return lf(value)
                except (TypeError, ValueError):
                    continue

        raise RuntimeError(f"No matching branch in match expression for value: {value!r}")

    def _lambda_type_matches(self, lf: LambdaFunction, value: Any) -> bool:
        """Check if a lambda's parameter type matches the given value for match dispatch."""
        if lf.function_type is None or not lf.function_type.parameters:
            # No typed parameter — matches anything (like Any[1])
            return True

        param = lf.function_type.parameters[0]
        gt = param.generic_type

        if gt.raw_type is None:
            # Check for unresolved type with a type_path
            type_path = getattr(gt, "type_path", "")
            if type_path:
                python_type = _PURE_TYPE_TO_PYTHON.get(type_path)
                if python_type is not None:
                    if type_path == "Integer" and isinstance(value, bool):
                        return False
                    return isinstance(value, python_type)
                if type_path == "Any":
                    return True
            # No type info — matches everything
            return True

        type_name = gt.raw_type.name

        # Any matches everything
        if type_name == "Any":
            return True

        # Check Python type mapping for primitives
        python_type = _PURE_TYPE_TO_PYTHON.get(type_name)
        if python_type is not None:
            # Special case: bool is a subclass of int in Python, but in Pure
            # Integer should not match Boolean values
            if type_name == "Integer" and isinstance(value, bool):
                return False
            return isinstance(value, python_type)

        # For class types, check if value is a DynamicCoreInstance with matching classifier
        if isinstance(value, DynamicCoreInstance):
            classifier = value.classifier
            if hasattr(classifier, "name") and hasattr(classifier, "path"):
                # Check exact name or path match
                if classifier.name == type_name or getattr(classifier, "path", None) == type_name:
                    return True
                # Check subtype relationship
                if hasattr(classifier, "is_subtype_of"):
                    target_type = self._model.resolve_type(type_name)
                    if target_type is not None and classifier.is_subtype_of(target_type):
                        return True
            return False

        return False

    def _eval_new(
        self,
        expr: FunctionExpression,
        context: VariableContext,
    ) -> Any:
        """Evaluate new(ClassName, [prop=value, ...]) — object instantiation."""
        params = expr.parameter_values
        if not params:
            raise RuntimeError("new requires at least 1 argument (class reference)")

        # First arg: class name or type reference
        first = params[0]
        if isinstance(first, InstanceValue) and first.values and isinstance(first.values[0], str):
            class_path = first.values[0]
        else:
            class_path = self.evaluate(first, context)
            if not isinstance(class_path, str):
                raise RuntimeError(f"new: expected class path string, got {type(class_path).__name__}")

        cls = self._model.get_class(class_path)
        instance = DynamicCoreInstance(name=None, classifier=cls)  # type: ignore[arg-type]  # Class used as M4 classifier

        # Remaining args are property assignments
        if len(params) > 1:
            props_arg = params[1]
            if isinstance(props_arg, InstanceValue):
                # Could be a list of key-value pairs or a dict-like structure
                for v in props_arg.values:
                    if isinstance(v, ValueSpecification):
                        val = self.evaluate(v, context)
                        if isinstance(val, tuple) and len(val) == 2:
                            instance.set_key_values(val[0], [val[1]])
                    elif isinstance(v, tuple) and len(v) == 2:
                        instance.set_key_values(v[0], [v[1]])
                    elif isinstance(v, dict):
                        for k, dv in v.items():
                            # Evaluate ValueSpecification values from parser
                            if isinstance(dv, ValueSpecification):
                                dv = self.evaluate(dv, context)
                            if isinstance(dv, list):
                                instance.set_key_values(k, dv)
                            else:
                                instance.set_key_values(k, [dv])
            else:
                evaluated = self.evaluate(props_arg, context)
                if isinstance(evaluated, dict):
                    for k, v in evaluated.items():
                        if isinstance(v, list):
                            instance.set_key_values(k, v)
                        else:
                            instance.set_key_values(k, [v])

        # Handle named property args (params beyond index 1 as key=value pairs)
        for i in range(2, len(params)):
            pv = params[i]
            val = self.evaluate(pv, context)
            if isinstance(val, tuple) and len(val) == 2:
                instance.set_key_values(val[0], [val[1]])

        # Validate constraints
        self._validate_constraints(instance, cls)

        return instance

    def _eval_copy(
        self,
        expr: FunctionExpression,
        context: VariableContext,
    ) -> Any:
        """Evaluate copy(source, prop=val, ...) — copy with overrides."""
        params = expr.parameter_values
        if not params:
            raise RuntimeError("copy requires at least 1 argument (source object)")

        source = self.evaluate(params[0], context)
        if not isinstance(source, DynamicCoreInstance):
            raise RuntimeError(f"copy: expected object, got {type(source).__name__}")

        # Create a new instance of the same class
        instance = DynamicCoreInstance(name=None, classifier=source.classifier)

        # Copy all properties from source
        for key in source.get_keys():
            instance.set_key_values(key, list(source.get_value_for_meta_property_to_many(key)))

        # Apply overrides — each param is an InstanceValue wrapping (name, ValueSpec) tuples
        for i in range(1, len(params)):
            pv = params[i]
            if isinstance(pv, InstanceValue):
                for v in pv.values:
                    if isinstance(v, tuple) and len(v) == 2:
                        prop_name, prop_val = v
                        if isinstance(prop_val, ValueSpecification):
                            prop_val = self.evaluate(prop_val, context)
                        instance.set_key_values(prop_name, [prop_val])
            else:
                val = self.evaluate(pv, context)
                if isinstance(val, tuple) and len(val) == 2:
                    instance.set_key_values(val[0], [val[1]])

        # Validate constraints
        cls = source.classifier
        if hasattr(cls, "constraints"):
            self._validate_constraints(instance, cls)

        return instance

    def _eval_eval(
        self,
        expr: FunctionExpression,
        context: VariableContext,
    ) -> Any:
        """Evaluate eval(lambda, args...) — apply a lambda to arguments."""
        params = expr.parameter_values
        if not params:
            raise RuntimeError("eval requires at least 1 argument (lambda)")

        fn = self.evaluate(params[0], context)
        args = [self.evaluate(p, context) for p in params[1:]]

        if callable(fn):
            return fn(*args)
        raise RuntimeError(f"eval: expected callable, got {type(fn).__name__}")

    def _eval_instance_of(
        self,
        expr: FunctionExpression,
        context: VariableContext,
    ) -> bool:
        """Evaluate instanceOf(value, Type) — check if value is instance of type."""
        params = expr.parameter_values
        if len(params) != 2:
            raise RuntimeError("instanceOf requires 2 arguments (value, type)")

        value = self.evaluate(params[0], context)
        type_ref = params[1]

        # Get the type name from the second argument
        type_name: str
        if isinstance(type_ref, InstanceValue) and type_ref.values:
            type_name = str(type_ref.values[0])
        else:
            type_name = str(self.evaluate(type_ref, context))

        # Check Python type mapping
        python_type = _PURE_TYPE_TO_PYTHON.get(type_name)
        if python_type is not None:
            return isinstance(value, python_type)

        # Check for DynamicCoreInstance classifier match
        if isinstance(value, DynamicCoreInstance):
            cls = value.classifier
            if hasattr(cls, "name") and cls.name == type_name:
                return True
            # Check qualified path
            if hasattr(cls, "_full_path") and cls._full_path == type_name:
                return True

        return False

    def _is_property_access(
        self,
        expr: FunctionExpression,
        context: VariableContext,
    ) -> bool:
        """Check if this expression is a property access on an object."""
        if not expr.parameter_values:
            return False
        # Evaluate the first arg to see if it's a DynamicCoreInstance
        # But we don't want side effects, so check if we can resolve it
        first = expr.parameter_values[0]
        if isinstance(first, VariableExpression):
            if context.has(first.name):
                val = context.get(first.name)
                if isinstance(val, DynamicCoreInstance):
                    # Check if the function name is a stored property on the instance
                    try:
                        val.get_property_value(expr.function_name)
                        return True
                    except KeyError:
                        pass
                    # Check if the function name is a derived (qualified) property
                    if self._get_qualified_property(val, expr.function_name) is not None:
                        return True
                    return False
        elif isinstance(first, (SimpleFunctionExpression, FunctionExpression)):
            # Could be a chained call - we can't cheaply check without evaluating
            # Fall through and let it try native/user function first
            pass
        return False

    def _eval_property_by_name(
        self,
        expr: FunctionExpression,
        context: VariableContext,
    ) -> Any:
        """Evaluate property(obj, 'propName', ...extraArgs) — parser-generated property access."""
        if len(expr.parameter_values) < 2:
            raise RuntimeError("property access requires 2 arguments (object, propertyName)")
        obj = self.evaluate(expr.parameter_values[0], context)
        prop_name = self.evaluate(expr.parameter_values[1], context)
        if not isinstance(prop_name, str):
            raise RuntimeError(f"Property name must be a string, got {type(prop_name).__name__}")
        if isinstance(obj, DynamicCoreInstance):
            # Check for derived (qualified) property first
            qp = self._get_qualified_property(obj, prop_name)
            if qp is not None and qp.expression_sequence:
                return self._eval_derived_property(obj, qp, context)
            value = obj.get_property_value(prop_name)
            # Qualified property access with extra parameters (e.g., indexed access)
            if len(expr.parameter_values) > 2:
                extra_args = [self.evaluate(pv, context) for pv in expr.parameter_values[2:]]
                if isinstance(value, list) and extra_args and isinstance(extra_args[0], int):
                    return value[extra_args[0]]
            return value
        # Try enum value access: EnumPath.Value (obj is a string like "test::Color")
        if isinstance(obj, str):
            try:
                enum = self._model.get_enumeration(obj)
                for ev in enum.values:
                    if ev.name == prop_name:
                        return ev
                raise RuntimeError(f"Enum '{obj}' has no value '{prop_name}'")
            except KeyError:
                pass
        raise RuntimeError(f"Cannot access property '{prop_name}' on {type(obj).__name__}")

    def _eval_property_access(
        self,
        expr: FunctionExpression,
        context: VariableContext,
    ) -> Any:
        """Evaluate property access: obj.propertyName or obj.propertyName(args)."""
        obj = self.evaluate(expr.parameter_values[0], context)
        if isinstance(obj, DynamicCoreInstance):
            # Check for derived (qualified) property first
            qp = self._get_qualified_property(obj, expr.function_name)
            if qp is not None and qp.expression_sequence:
                return self._eval_derived_property(obj, qp, context)
            # Fall back to stored property
            value = obj.get_property_value(expr.function_name)
            # Qualified property access with parameters, e.g. $person.address(0)
            if len(expr.parameter_values) > 1:
                extra_args = [self.evaluate(pv, context) for pv in expr.parameter_values[1:]]
                # If the value is a list and first extra arg is an int, treat as index
                if isinstance(value, list) and len(extra_args) >= 1 and isinstance(extra_args[0], int):
                    return value[extra_args[0]]
            return value
        raise RuntimeError(f"Cannot access property '{expr.function_name}' on {type(obj).__name__}")

    def _resolve_native(self, function_name: str) -> Callable[..., Any] | None:
        """Try to resolve a function name to a native implementation."""
        # Direct lookup
        fn = self._registry.get(function_name)
        if fn is not None:
            return fn

        # Try common Pure function path prefixes
        prefixes = [
            "meta::pure::functions::collection",
            "meta::pure::functions::string",
            "meta::pure::functions::math",
            "meta::pure::functions::lang",
            "meta::pure::functions::io",
        ]
        for prefix in prefixes:
            fn = self._registry.get(f"{prefix}::{function_name}")
            if fn is not None:
                return fn

        return None

    def _call_user_function(
        self,
        func: ConcreteFunctionDefinition,
        args: list[Any],
    ) -> Any:
        """Call a user-defined Pure function with the given arguments."""
        # Build context with parameter bindings
        params = func.function_type.parameters
        bindings: dict[str, Any] = {}
        for i, param in enumerate(params):
            if i < len(args):
                bindings[param.name] = args[i]
        ctx = VariableContext(bindings=bindings)
        return self.evaluate_sequence(func.expression_sequence, ctx)

    def _eval_arithmetic_op(self, op: str, args: list[Any]) -> Any:
        """Evaluate arithmetic operators, handling string concatenation for 'plus'."""
        if op == "plus":
            if all(isinstance(a, str) for a in args):
                return "".join(args)
            if all(isinstance(a, (int, float)) for a in args):
                result: int | float = 0
                for a in args:
                    result = result + a
                return result
            # Mixed types — try string coercion if any arg is a string
            if any(isinstance(a, str) for a in args):
                return "".join(str(a) for a in args)
            return _NOT_HANDLED
        if op == "minus" and len(args) == 2:
            return args[0] - args[1]
        if op == "minus" and len(args) == 1:
            return -args[0]
        if op == "times" and len(args) == 2:
            return args[0] * args[1]
        if op == "divide" and len(args) == 2:
            return args[0] / args[1]
        return _NOT_HANDLED

    @staticmethod
    def _eval_comparison_op(op: str, a: Any, b: Any) -> bool:
        match op:
            case "lessThan":
                return a < b  # type: ignore[no-any-return]
            case "greaterThan":
                return a > b  # type: ignore[no-any-return]
            case "lessThanEqual":
                return a <= b  # type: ignore[no-any-return]
            case "greaterThanEqual":
                return a >= b  # type: ignore[no-any-return]
            case "equal":
                return a == b  # type: ignore[no-any-return]
            case "notEqual":
                return a != b  # type: ignore[no-any-return]
            case _:
                raise RuntimeError(f"Unknown comparison: {op}")

    @staticmethod
    def _eval_boolean_op(op: str, a: Any, b: Any) -> bool:
        match op:
            case "and":
                return bool(a and b)
            case "or":
                return bool(a or b)
            case _:
                raise RuntimeError(f"Unknown boolean op: {op}")

    def _get_qualified_property(
        self,
        instance: DynamicCoreInstance,
        prop_name: str,
    ) -> Any:
        """Look up a QualifiedProperty (derived property) on the instance's classifier."""
        from legend.core.m3.types import Class

        classifier = instance.classifier
        if not isinstance(classifier, Class):
            return None
        # Check own qualified properties
        for qp in classifier.qualified_properties:
            if qp.name == prop_name:
                return qp
        # Check inherited qualified properties
        for gen_type in classifier.all_generalizations():
            if isinstance(gen_type, Class):
                for qp in gen_type.qualified_properties:
                    if qp.name == prop_name:
                        return qp
        return None

    def _eval_derived_property(
        self,
        instance: DynamicCoreInstance,
        qp: Any,
        context: VariableContext,
    ) -> Any:
        """Evaluate a derived (qualified) property by running its expression body with $this bound."""
        this_ctx = context.with_binding("this", instance)
        return self.evaluate_sequence(qp.expression_sequence, this_ctx)

    def _validate_constraints(
        self,
        instance: DynamicCoreInstance,
        cls: Class,
    ) -> None:
        """Evaluate all constraints (own + inherited) on a newly created instance."""
        constraints = self._collect_all_constraints(cls)
        this_ctx = VariableContext(bindings={"this": instance})

        for constraint in constraints:
            if constraint.function_definition is None:
                continue
            result = self.evaluate_sequence(
                constraint.function_definition.expression_sequence,
                this_ctx,
            )
            if not result:
                # Try to evaluate the message function if present
                message: str | None = None
                if constraint.message_function is not None:
                    message = self.evaluate_sequence(
                        constraint.message_function.expression_sequence,
                        this_ctx,
                    )
                raise ConstraintViolationError(
                    constraint_name=constraint.name,
                    class_name=cls.path or cls.name,
                    message=message,
                )

    @staticmethod
    def _collect_all_constraints(cls: Class) -> list[Constraint]:
        """Collect constraints from the class and all its superclasses."""
        from legend.core.m3.types import Class as ClassType

        constraints = list(cls.constraints)
        seen_names = {c.name for c in constraints}
        for gen_type in cls.all_generalizations():
            if isinstance(gen_type, ClassType):
                for c in gen_type.constraints:
                    if c.name not in seen_names:
                        constraints.append(c)
                        seen_names.add(c.name)
        return constraints

    def _wrap_lambda(
        self,
        lf: LambdaFunction,
        context: VariableContext,
    ) -> Callable[..., Any]:
        """Wrap a LambdaFunction as a Python callable that captures the current context."""

        def invoke(*args: Any) -> Any:
            bindings: dict[str, Any] = {}
            if lf.function_type and lf.function_type.parameters:
                for i, param in enumerate(lf.function_type.parameters):
                    if i < len(args):
                        bindings[param.name] = args[i]
            inner_ctx = context.with_bindings(bindings) if bindings else context
            return self.evaluate_sequence(lf.expression_sequence, inner_ctx)

        return invoke
