"""Service executor: resolve and run services with parameter binding."""

from __future__ import annotations

from typing import Any

from legend.core.m3.graph import PureModel
from legend.core.m3.service import (
    PureMultiExecution,
    PureSingleExecution,
    Service,
    ServiceExecution,
)
from legend.interpreter.interpreter import PureInterpreter


class ServiceExecutionError(Exception):
    """Raised when a service cannot be executed."""

    pass


class ServiceExecutor:
    """Executes services by resolving function references and binding parameters."""

    def __init__(self, model: PureModel, connection: Any = None) -> None:
        self._model = model
        self._connection = connection
        self._interpreter = PureInterpreter(model)

    @property
    def model(self) -> PureModel:
        return self._model

    def execute(self, service_path: str, parameters: dict[str, Any] | None = None) -> Any:
        """Execute a service with the given parameters.

        Args:
            service_path: Fully qualified path to the service.
            parameters: Mapping of parameter names to values.

        Returns:
            The result of executing the service's function.

        Raises:
            ServiceExecutionError: If the service or its function cannot be found,
                or if required parameters are missing.
        """
        params = parameters or {}

        # Look up service
        try:
            service = self._model.get_service(service_path)
        except KeyError:
            raise ServiceExecutionError(f"Service not found: {service_path}")

        # Validate parameters
        self._validate_parameters(service, params)

        # Resolve function path from execution
        execution = service.execution
        function_path = self._resolve_function_path(service, execution, params)

        if not function_path:
            raise ServiceExecutionError(f"Service '{service_path}' has no function to execute")

        # Build argument list in the order declared by the function
        try:
            funcs = self._model.get_functions(function_path)
        except KeyError:
            raise ServiceExecutionError(f"Function '{function_path}' not found for service '{service_path}'")

        func = funcs[0]
        args: list[Any] = []
        for func_param in func.function_type.parameters:
            if func_param.name in params:
                args.append(params[func_param.name])

        return self._interpreter.execute(function_path, args)

    def _validate_parameters(self, service: Service, params: dict[str, Any]) -> None:
        """Validate that required parameters are provided and types are compatible."""
        for sp in service.parameters:
            if sp.multiplicity.is_required and sp.name not in params:
                raise ServiceExecutionError(f"Missing required parameter '{sp.name}' for service '{service.path}'")

            if sp.name in params:
                value = params[sp.name]
                # Basic type validation
                if sp.type.raw_type is not None:
                    type_name = sp.type.raw_type.name
                    self._check_type(sp.name, value, type_name, service.path)

    def _check_type(self, param_name: str, value: Any, expected_type: str, service_path: str) -> None:
        """Check that a parameter value matches the expected Pure type."""
        type_checks: dict[str, type | tuple[type, ...]] = {
            "String": str,
            "Integer": int,
            "Float": (int, float),
            "Decimal": (int, float),
            "Number": (int, float),
            "Boolean": bool,
        }
        expected_python = type_checks.get(expected_type)
        if expected_python is not None:
            # In Python, bool is a subclass of int; don't accept bool for Integer
            if expected_type == "Integer" and isinstance(value, bool):
                raise ServiceExecutionError(
                    f"Parameter '{param_name}' of service '{service_path}' "
                    f"expected {expected_type}, got {type(value).__name__}"
                )
            if not isinstance(value, expected_python):
                raise ServiceExecutionError(
                    f"Parameter '{param_name}' of service '{service_path}' "
                    f"expected {expected_type}, got {type(value).__name__}"
                )

    def _resolve_function_path(
        self,
        service: Service,
        execution: ServiceExecution,
        params: dict[str, Any],
    ) -> str:
        """Resolve which function path to use for execution."""
        if isinstance(execution, PureSingleExecution):
            return execution.function_path

        if isinstance(execution, PureMultiExecution):
            # Multi-execution: all keyed executions use the same function
            return execution.function_path

        return ""
