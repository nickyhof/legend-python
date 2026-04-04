from __future__ import annotations

from legend.core.m3.associations import Association
from legend.core.m3.functions import ConcreteFunctionDefinition, NativeFunction
from legend.core.m3.generic_types import Generalization, GenericType
from legend.core.m3.mapping import Mapping
from legend.core.m3.packages import Package, PackageableElement
from legend.core.m3.profiles import Profile
from legend.core.m3.service import Service
from legend.core.m3.types import AnyType, Class, Enumeration, NilType, PrimitiveType, Type, make_generic_type
from legend.core.m4.model_repository import ModelRepository


class PureModel:
    """The fully compiled, linked, validated in-memory model graph."""

    def __init__(self) -> None:
        self.repository = ModelRepository()
        self._root_package = Package(name="Root")

        # Element registries by path
        self._types: dict[str, Type] = {}
        self._classes: dict[str, Class] = {}
        self._enumerations: dict[str, Enumeration] = {}
        self._functions: dict[str, list[ConcreteFunctionDefinition]] = {}
        self._native_functions: dict[str, list[NativeFunction]] = {}
        self._associations: dict[str, Association] = {}
        self._profiles: dict[str, Profile] = {}
        self._mappings: dict[str, Mapping] = {}
        self._services: dict[str, Service] = {}

        # Bootstrap primitive types and Any/Nil
        self._bootstrap_types()

    @property
    def root_package(self) -> Package:
        return self._root_package

    def _bootstrap_types(self) -> None:
        """Register the built-in primitive types and Any/Nil."""
        self._any_type = AnyType()
        self._nil_type = NilType()
        self._register_type(self._any_type)
        self._register_type(self._nil_type)

        any_generic = make_generic_type(self._any_type)

        primitives = ["String", "Integer", "Float", "Decimal", "Boolean", "Date", "StrictDate", "DateTime", "Number"]
        self._primitive_types: dict[str, PrimitiveType] = {}
        for name in primitives:
            pt = PrimitiveType(name=name, generalizations=[Generalization(general=any_generic)])
            self._primitive_types[name] = pt
            self._register_type(pt)

        # Number is the supertype of Integer, Float, Decimal
        number_generic = make_generic_type(self._primitive_types["Number"])
        for name in ("Integer", "Float", "Decimal"):
            self._primitive_types[name].generalizations = [Generalization(general=number_generic)]

        # Date hierarchy: DateTime and StrictDate extend Date
        date_generic = make_generic_type(self._primitive_types["Date"])
        for name in ("DateTime", "StrictDate"):
            self._primitive_types[name].generalizations = [Generalization(general=date_generic)]

    def _register_type(self, t: Type) -> None:
        self._types[t.path] = t

    # --- Accessors ---

    @property
    def any_type(self) -> AnyType:
        return self._any_type

    @property
    def nil_type(self) -> NilType:
        return self._nil_type

    def get_primitive_type(self, name: str) -> PrimitiveType:
        pt = self._primitive_types.get(name)
        if pt is None:
            raise KeyError(f"Unknown primitive type: {name}")
        return pt

    def get_type(self, path: str) -> Type:
        t = self._types.get(path)
        if t is None:
            raise KeyError(f"Type not found: {path}")
        return t

    def get_class(self, path: str) -> Class:
        cls = self._classes.get(path)
        if cls is None:
            raise KeyError(f"Class not found: {path}")
        return cls

    def get_enumeration(self, path: str) -> Enumeration:
        enum = self._enumerations.get(path)
        if enum is None:
            raise KeyError(f"Enumeration not found: {path}")
        return enum

    def get_functions(self, path: str) -> list[ConcreteFunctionDefinition]:
        funcs = self._functions.get(path)
        if funcs is None:
            raise KeyError(f"Function not found: {path}")
        return funcs

    def get_association(self, path: str) -> Association:
        assoc = self._associations.get(path)
        if assoc is None:
            raise KeyError(f"Association not found: {path}")
        return assoc

    def get_profile(self, path: str) -> Profile:
        prof = self._profiles.get(path)
        if prof is None:
            raise KeyError(f"Profile not found: {path}")
        return prof

    def get_mapping(self, path: str) -> Mapping:
        m = self._mappings.get(path)
        if m is None:
            raise KeyError(f"Mapping not found: {path}")
        return m

    def get_service(self, path: str) -> Service:
        svc = self._services.get(path)
        if svc is None:
            raise KeyError(f"Service not found: {path}")
        return svc

    def get_element(self, path: str) -> PackageableElement | None:
        """Look up any element by its full path."""
        for registry in (
            self._types,
            self._classes,
            self._enumerations,
            self._associations,
            self._profiles,
            self._mappings,
            self._services,
        ):
            if path in registry:
                return registry[path]
        if path in self._functions:
            funcs = self._functions[path]
            return funcs[0] if funcs else None
        return None

    # --- Registration ---

    def get_or_create_package(self, path: str) -> Package:
        """Get or create a package at the given '::'-separated path."""
        parts = path.split("::")
        current = self._root_package
        for part in parts:
            current = current.get_or_create_package(part)
        return current

    def add_class(self, cls: Class) -> None:
        self._classes[cls.path] = cls
        self._register_type(cls)

    def add_enumeration(self, enum: Enumeration) -> None:
        self._enumerations[enum.path] = enum
        self._register_type(enum)

    def add_function(self, func: ConcreteFunctionDefinition) -> None:
        self._functions.setdefault(func.path, []).append(func)

    def add_native_function(self, func: NativeFunction) -> None:
        self._native_functions.setdefault(func.path, []).append(func)

    def add_association(self, assoc: Association) -> None:
        self._associations[assoc.path] = assoc

    def add_profile(self, prof: Profile) -> None:
        self._profiles[prof.path] = prof

    def add_mapping(self, mapping: Mapping) -> None:
        self._mappings[mapping.path] = mapping

    def add_service(self, service: Service) -> None:
        self._services[service.path] = service

    def resolve_type(self, name: str) -> Type | None:
        """Resolve a type by simple name or full path."""
        if name in self._types:
            return self._types[name]
        # Try primitive types by simple name
        if name in self._primitive_types:
            return self._primitive_types[name]
        if name == "Any":
            return self._any_type
        if name == "Nil":
            return self._nil_type
        return None

    def make_generic_type_from_name(self, type_name: str) -> GenericType:
        """Create a GenericType from a type name, resolving primitives and Any/Nil."""
        t = self.resolve_type(type_name)
        if t is None:
            # Return an unresolved generic type — will be resolved during compilation
            return GenericType()
        return make_generic_type(t)

    # --- Multiplicity helpers ---

    @staticmethod
    def multiplicity_one() -> GenericType:
        """Shortcut for the common case of [1] multiplicity."""
        return GenericType()

    def string_type(self) -> GenericType:
        return make_generic_type(self.get_primitive_type("String"))

    def integer_type(self) -> GenericType:
        return make_generic_type(self.get_primitive_type("Integer"))

    def float_type(self) -> GenericType:
        return make_generic_type(self.get_primitive_type("Float"))

    def boolean_type(self) -> GenericType:
        return make_generic_type(self.get_primitive_type("Boolean"))

    def date_type(self) -> GenericType:
        return make_generic_type(self.get_primitive_type("Date"))

    def to_pure(self) -> str:
        """Generate Pure source text for the entire model."""
        from legend.codegen.pure_generator import PureCodeGenerator

        return PureCodeGenerator().generate_model(self)
