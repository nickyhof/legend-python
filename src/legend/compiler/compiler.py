"""Main PureCompiler: orchestrates the multi-pass compilation pipeline."""

from __future__ import annotations

from collections.abc import Sequence

from legend.compiler.errors import PureCompilationError, PureCompilationException
from legend.compiler.import_resolution import resolve_imports
from legend.compiler.lambda_inference import infer_lambda_types
from legend.compiler.milestoning_processor import apply_milestoning
from legend.compiler.post_processor import post_process
from legend.compiler.symbol_registration import register_symbols
from legend.compiler.validator import validate
from legend.core.m3.functions import ConcreteFunctionDefinition
from legend.core.m3.graph import PureModel
from legend.core.m3.packages import PackageableElement
from legend.core.m3.types import Class
from legend.language.parser import ImportStatement


class PureCompiler:
    """Transforms a list of parsed (unlinked) PackageableElements into a
    validated, linked PureModel.

    Pipeline:
        1. Symbol registration -- register elements into the model's package tree
        2. Import resolution -- build a mapping of simple names available via imports
        3. Post-processing -- resolve type references, link generalizations, process associations
        4. Validation -- verify all references resolved, no duplicate properties, etc.
    """

    def __init__(self, model: PureModel | None = None) -> None:
        self._model = model or PureModel()

    @property
    def model(self) -> PureModel:
        return self._model

    def compile(
        self,
        elements: Sequence[PackageableElement | ImportStatement],
    ) -> PureModel:
        """Run the full compilation pipeline.

        Args:
            elements: Parsed (unlinked) elements and import statements from the parser.

        Returns:
            The populated and validated PureModel.

        Raises:
            PureCompilationException: If any compilation errors are found.
        """
        all_errors: list[PureCompilationError] = []

        # Separate imports from packageable elements
        imports: list[ImportStatement] = []
        packageable: list[PackageableElement] = []
        for el in elements:
            if isinstance(el, ImportStatement):
                imports.append(el)
            else:
                packageable.append(el)

        # Pass 1: Symbol registration
        registration_errors = register_symbols(packageable, self._model)
        all_errors.extend(registration_errors)

        # If registration has errors (e.g. duplicates), bail early
        if all_errors:
            raise PureCompilationException(all_errors)

        # Pass 1.5: Milestoning — detect temporal stereotypes and inject properties
        for el in packageable:
            if isinstance(el, Class):
                apply_milestoning(el, self._model)

        # Pass 1.6: Import resolution
        import_map, import_errors = resolve_imports(imports, self._model)
        all_errors.extend(import_errors)

        if all_errors:
            raise PureCompilationException(all_errors)

        # Pass 2: Post-processing (type resolution + linking)
        post_errors = post_process(packageable, self._model, import_map=import_map)
        all_errors.extend(post_errors)

        # Pass 2.5: Lambda type inference for collection operations
        for el in packageable:
            if isinstance(el, ConcreteFunctionDefinition):
                infer_lambda_types(el.expression_sequence, self._model)

        # Pass 3: Validation
        validation_errors = validate(packageable, self._model)
        all_errors.extend(validation_errors)

        if all_errors:
            raise PureCompilationException(all_errors)

        return self._model
