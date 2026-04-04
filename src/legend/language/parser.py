from __future__ import annotations

from legend.core.m3.associations import Association
from legend.core.m3.functions import ConcreteFunctionDefinition, FunctionType
from legend.core.m3.generic_types import Generalization, GenericType, TypeParameter
from legend.core.m3.mapping import (
    AssociationMapping,
    ClassMapping,
    Mapping,
    PropertyMapping,
    RelationalClassMapping,
)
from legend.core.m3.multiplicity import (
    PURE_ONE,
    ZERO_MANY,
    Multiplicity,
)
from legend.core.m3.packages import PackageableElement
from legend.core.m3.profiles import Profile, Stereotype, Tag
from legend.core.m3.properties import Property, QualifiedProperty
from legend.core.m3.service import (
    KeyedExecution,
    PureMultiExecution,
    PureSingleExecution,
    Service,
    ServiceExecution,
    ServiceParameter,
)
from legend.core.m3.types import Class, Enumeration, EnumValue, StereotypePtr, TaggedValue, TagPtr
from legend.core.m3.values import (
    Constraint,
    FunctionExpression,
    InstanceValue,
    LambdaFunction,
    ValueSpecification,
    VariableExpression,
)
from legend.core.m4.source_information import SourceInformation
from legend.language.lexer import Token, TokenType, tokenize
from legend.language.unresolved import UnresolvedGenericType


class ParseError(Exception):
    def __init__(self, message: str, token: Token | None = None) -> None:
        loc = f" at {token.line}:{token.column}" if token else ""
        super().__init__(f"{message}{loc}")
        self.token = token


# ---------------------------------------------------------------------------
# Helper: unresolved generic type from a path string
# ---------------------------------------------------------------------------


def _unresolved(path: str) -> UnresolvedGenericType:
    return UnresolvedGenericType(type_path=path)


def _make_source_info(
    source_id: str,
    start: Token,
    end: Token | None = None,
) -> SourceInformation:
    end = end or start
    return SourceInformation(
        source_id=source_id,
        start_line=start.line,
        start_column=start.column,
        end_line=end.line,
        end_column=end.column,
    )


# ---------------------------------------------------------------------------
# Import statement (lightweight container)
# ---------------------------------------------------------------------------


class ImportStatement:
    """Represents ``import my::domain::*;``."""

    def __init__(self, path: str, source_information: SourceInformation | None = None) -> None:
        self.path = path
        self.source_information = source_information

    def __repr__(self) -> str:
        return f"ImportStatement({self.path!r})"


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


class Parser:
    """Recursive-descent parser for a subset of Pure syntax."""

    def __init__(self, tokens: list[Token], source_id: str = "<input>") -> None:
        self.tokens = tokens
        self.pos = 0
        self.source_id = source_id

    # -- Token helpers -------------------------------------------------------

    def _current(self) -> Token:
        return self.tokens[self.pos]

    def _peek(self) -> TokenType:
        return self.tokens[self.pos].type

    def _peek_value(self) -> str:
        return self.tokens[self.pos].value

    def _at(self, *types: TokenType) -> bool:
        return self._peek() in types

    def _advance(self) -> Token:
        tok = self.tokens[self.pos]
        if tok.type != TokenType.EOF:
            self.pos += 1
        return tok

    def _expect(self, tt: TokenType) -> Token:
        tok = self._current()
        if tok.type != tt:
            raise ParseError(f"Expected {tt.name}, got {tok.type.name} ({tok.value!r})", tok)
        return self._advance()

    def _match(self, tt: TokenType) -> Token | None:
        if self._peek() == tt:
            return self._advance()
        return None

    def _src(self, start: Token, end: Token | None = None) -> SourceInformation:
        return _make_source_info(self.source_id, start, end)

    # Tokens that can be used as identifiers in certain contexts (e.g.
    # member names inside service/mapping blocks).
    _IDENTIFIER_LIKE = frozenset(
        {
            TokenType.IDENTIFIER,
            TokenType.FUNCTION,
            TokenType.MAPPING,
            TokenType.CLASS,
            TokenType.NATIVE,
            TokenType.CONSTRAINT,
            TokenType.SERVICE,
        }
    )

    def _expect_identifier_like(self) -> Token:
        """Consume the current token if it is an identifier or a keyword that
        can appear as a member name (e.g. ``function``, ``mapping``)."""
        tok = self._current()
        if tok.type in self._IDENTIFIER_LIKE:
            return self._advance()
        raise ParseError(f"Expected identifier, got {tok.type.name} ({tok.value!r})", tok)

    # -- Top-level -----------------------------------------------------------

    def parse(self) -> list[PackageableElement | ImportStatement]:
        """Parse the entire source and return a list of top-level elements."""
        elements: list[PackageableElement | ImportStatement] = []
        while not self._at(TokenType.EOF):
            elements.append(self._parse_top_level())
        return elements

    def _parse_top_level(self) -> PackageableElement | ImportStatement:
        # Skip section markers: ###Mapping, ###Service, etc.
        while self._at(TokenType.HASH):
            # Consume all # tokens and the following identifier
            while self._match(TokenType.HASH):
                pass
            if self._at(TokenType.IDENTIFIER) or self._at(TokenType.MAPPING) or self._at(TokenType.SERVICE):
                self._advance()  # skip section name

        # Check for stereotype annotations <<profile.stereotype>>
        stereotypes: list[StereotypePtr] = []
        if (
            self._at(TokenType.LT)
            and self.pos + 1 < len(self.tokens)
            and self.tokens[self.pos + 1].type == TokenType.LT
        ):
            stereotypes = self._parse_stereotype_annotations()

        # Check for tagged values {profile.tag = 'value', ...}
        tagged_values: list[TaggedValue] = []
        if self._at(TokenType.LBRACE) and not stereotypes:
            # Look ahead to distinguish tagged values from other braces
            saved = self.pos
            try:
                self._advance()  # skip {
                # Try parsing profile.tag = value pattern
                profile_name, _, _ = self._parse_qualified_name()
                if self._at(TokenType.DOT):
                    self._advance()
                    tag_name = self._expect(TokenType.IDENTIFIER).value
                    self._expect(TokenType.ASSIGN)
                    tag_value_tok = self._expect(TokenType.STRING)
                    tv = TaggedValue(tag=TagPtr(profile=profile_name, value=tag_name), value=tag_value_tok.value)
                    tagged_values.append(tv)
                    while self._match(TokenType.COMMA):
                        profile_name, _, _ = self._parse_qualified_name()
                        self._expect(TokenType.DOT)
                        tag_name = self._expect(TokenType.IDENTIFIER).value
                        self._expect(TokenType.ASSIGN)
                        tag_value_tok = self._expect(TokenType.STRING)
                        tv = TaggedValue(tag=TagPtr(profile=profile_name, value=tag_name), value=tag_value_tok.value)
                        tagged_values.append(tv)
                    self._expect(TokenType.RBRACE)
                else:
                    self.pos = saved
            except ParseError:
                self.pos = saved
                tagged_values = []

        tt = self._peek()
        if tt == TokenType.CLASS:
            cls = self._parse_class()
            cls.stereotypes = stereotypes or cls.stereotypes
            cls.tagged_values = tagged_values or cls.tagged_values
            return cls
        if tt == TokenType.ENUM:
            enum = self._parse_enum()
            if stereotypes:
                enum.stereotypes = stereotypes
            return enum
        if tt == TokenType.FUNCTION:
            return self._parse_function()
        if tt == TokenType.ASSOCIATION:
            return self._parse_association()
        if tt == TokenType.PROFILE:
            return self._parse_profile()
        if tt == TokenType.IMPORT:
            return self._parse_import()
        if tt == TokenType.MAPPING:
            return self._parse_mapping()
        if tt == TokenType.SERVICE:
            return self._parse_service()
        raise ParseError(f"Unexpected token {tt.name}", self._current())

    # -- Qualified name ------------------------------------------------------

    def _parse_qualified_name(self) -> tuple[str, Token, Token]:
        """Parse ``a::b::c`` and return (path, first_token, last_token)."""
        start = self._current()
        name = self._expect(TokenType.IDENTIFIER).value
        while (
            self._at(TokenType.COLONCOLON)
            and self.pos + 1 < len(self.tokens)
            and self.tokens[self.pos + 1].type == TokenType.IDENTIFIER
        ):
            self._advance()  # consume ::
            name += "::" + self._expect(TokenType.IDENTIFIER).value
        end = self.tokens[self.pos - 1]
        return name, start, end

    # -- Import --------------------------------------------------------------

    def _parse_import(self) -> ImportStatement:
        start = self._expect(TokenType.IMPORT)
        path, _, _ = self._parse_qualified_name()
        if self._match(TokenType.COLONCOLON):
            self._expect(TokenType.STAR)
            path += "::*"
        self._expect(TokenType.SEMICOLON)
        end = self.tokens[self.pos - 1]
        return ImportStatement(path, self._src(start, end))

    # -- Stereotype annotations -----------------------------------------------

    def _parse_stereotype_annotations(self) -> list[StereotypePtr]:
        """Parse ``<<profile.stereotype, profile2.stereotype2>>``."""
        stereotypes: list[StereotypePtr] = []
        self._expect(TokenType.LT)
        self._expect(TokenType.LT)
        # Parse one or more profile.stereotype references
        while True:
            profile_name, _, _ = self._parse_qualified_name()
            self._expect(TokenType.DOT)
            stereotype_name = self._expect(TokenType.IDENTIFIER).value
            stereotypes.append(StereotypePtr(profile=profile_name, value=stereotype_name))
            if not self._match(TokenType.COMMA):
                break
        self._expect(TokenType.GT)
        self._expect(TokenType.GT)
        return stereotypes

    # -- Class ---------------------------------------------------------------

    def _parse_class(self) -> Class:
        start = self._expect(TokenType.CLASS)

        # Stereotypes may appear after Class keyword: Class <<profile.st>> Name
        inline_stereotypes: list[StereotypePtr] = []
        if (
            self._at(TokenType.LT)
            and self.pos + 1 < len(self.tokens)
            and self.tokens[self.pos + 1].type == TokenType.LT
        ):
            inline_stereotypes = self._parse_stereotype_annotations()

        # Tagged values may appear after Class keyword: Class {profile.tag = 'val'} Name
        inline_tagged_values: list[TaggedValue] = []
        if self._at(TokenType.LBRACE):
            saved = self.pos
            try:
                self._advance()
                pn, _, _ = self._parse_qualified_name()
                if self._at(TokenType.DOT):
                    self._advance()
                    tn = self._expect(TokenType.IDENTIFIER).value
                    self._expect(TokenType.ASSIGN)
                    tv = self._expect(TokenType.STRING)
                    inline_tagged_values.append(TaggedValue(tag=TagPtr(profile=pn, value=tn), value=tv.value))
                    while self._match(TokenType.COMMA):
                        pn, _, _ = self._parse_qualified_name()
                        self._expect(TokenType.DOT)
                        tn = self._expect(TokenType.IDENTIFIER).value
                        self._expect(TokenType.ASSIGN)
                        tv = self._expect(TokenType.STRING)
                        inline_tagged_values.append(TaggedValue(tag=TagPtr(profile=pn, value=tn), value=tv.value))
                    self._expect(TokenType.RBRACE)
                else:
                    self.pos = saved
            except ParseError:
                self.pos = saved
                inline_tagged_values = []

        name, _, _ = self._parse_qualified_name()

        # Type parameters: Class Pair<K, V> or Class MyList<T extends Comparable>
        type_parameters: list[TypeParameter] = []
        if self._match(TokenType.LT):
            type_parameters.append(self._parse_type_parameter())
            while self._match(TokenType.COMMA):
                type_parameters.append(self._parse_type_parameter())
            self._expect(TokenType.GT)

        # Generalizations
        generalizations: list[Generalization] = []
        if self._match(TokenType.EXTENDS):
            gen_name, _, _ = self._parse_qualified_name()
            gen_type_args: list[GenericType] = []
            if self._match(TokenType.LT):
                gen_type_args.append(self._parse_type_reference())
                while self._match(TokenType.COMMA):
                    gen_type_args.append(self._parse_type_reference())
                self._expect(TokenType.GT)
            gen_gt = _unresolved(gen_name)
            gen_gt.type_arguments = gen_type_args
            generalizations.append(Generalization(general=gen_gt))
            while self._match(TokenType.COMMA):
                gen_name, _, _ = self._parse_qualified_name()
                gen_type_args = []
                if self._match(TokenType.LT):
                    gen_type_args.append(self._parse_type_reference())
                    while self._match(TokenType.COMMA):
                        gen_type_args.append(self._parse_type_reference())
                    self._expect(TokenType.GT)
                gen_gt = _unresolved(gen_name)
                gen_gt.type_arguments = gen_type_args
                generalizations.append(Generalization(general=gen_gt))

        # Pre-body constraint block: Class Foo [name: expr, ...] { ... }
        constraints: list[Constraint] = []
        if self._at(TokenType.LBRACKET):
            self._advance()
            while not self._at(TokenType.RBRACKET, TokenType.EOF):
                constraints.append(self._parse_constraint_in_bracket())
                self._match(TokenType.COMMA)
            self._expect(TokenType.RBRACKET)

        self._expect(TokenType.LBRACE)

        # Members: constraints (~ or constraint keyword), properties, derived properties
        properties: list[Property] = []
        qualified_properties: list[QualifiedProperty] = []

        while not self._at(TokenType.RBRACE, TokenType.EOF):
            # Constraint with ~ prefix (legacy syntax)
            if self._at(TokenType.TILDE):
                constraints.append(self._parse_constraint())
            # Constraint with 'constraint' keyword
            elif self._at(TokenType.CONSTRAINT):
                constraints.append(self._parse_constraint_keyword())
            # Property or derived property — peek ahead to distinguish
            elif self._at(TokenType.IDENTIFIER):
                qp = self._try_parse_derived_property()
                if qp is not None:
                    qualified_properties.append(qp)
                else:
                    properties.append(self._parse_property())
            else:
                raise ParseError(
                    f"Unexpected token in class body: {self._peek().name}",
                    self._current(),
                )

        end = self._expect(TokenType.RBRACE)

        # Split qualified name into package path and simple name
        simple_name, _pkg_path = _split_name(name)

        cls = Class(
            name=simple_name,
            generalizations=generalizations,
            properties=properties,
            qualified_properties=qualified_properties,
            constraints=constraints,
            type_parameters=type_parameters,
            source_information=self._src(start, end),
        )
        cls._full_path = name  # type: ignore[attr-defined]
        if inline_stereotypes:
            cls.stereotypes = inline_stereotypes
        if inline_tagged_values:
            cls.tagged_values = inline_tagged_values
        for p in properties:
            p.owner = cls
        for qp in qualified_properties:
            qp.owner = cls
        for g in generalizations:
            g.specific = cls
        return cls

    # -- Constraint ----------------------------------------------------------

    def _parse_constraint(self) -> Constraint:
        start = self._expect(TokenType.TILDE)
        name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.COLON)

        # Parse the constraint body as a lambda-like expression
        body = self._parse_expression()
        end = self.tokens[self.pos - 1]

        lam = LambdaFunction(
            expression_sequence=[body],
            source_information=self._src(start, end),
        )

        # Optional message
        message_fn: LambdaFunction | None = None
        # Semicolon optional after constraint
        self._match(TokenType.SEMICOLON)

        return Constraint(
            name=name,
            function_definition=lam,
            message_function=message_fn,
            source_information=self._src(start, end),
        )

    def _parse_constraint_keyword(self) -> Constraint:
        """Parse ``constraint validAge: $this.age >= 0 && $this.age <= 150;``."""
        start = self._expect(TokenType.CONSTRAINT)
        name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.COLON)

        # Parse the constraint body as a lambda-like expression
        body = self._parse_expression()
        end = self.tokens[self.pos - 1]

        lam = LambdaFunction(
            expression_sequence=[body],
            source_information=self._src(start, end),
        )

        # Optional message
        message_fn: LambdaFunction | None = None
        # Semicolon after constraint
        self._match(TokenType.SEMICOLON)

        return Constraint(
            name=name,
            function_definition=lam,
            message_function=message_fn,
            source_information=self._src(start, end),
        )

    def _parse_constraint_in_bracket(self) -> Constraint:
        """Parse ``name: expr`` inside a ``[...]`` constraint block."""
        start = self._current()
        name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.COLON)
        body = self._parse_expression()
        end = self.tokens[self.pos - 1]

        lam = LambdaFunction(
            expression_sequence=[body],
            source_information=self._src(start, end),
        )

        return Constraint(
            name=name,
            function_definition=lam,
            message_function=None,
            source_information=self._src(start, end),
        )

    # -- Derived property ----------------------------------------------------

    def _try_parse_derived_property(self) -> QualifiedProperty | None:
        """Try to parse a derived property: ``name() {body}: Type[mult];``.

        Returns *None* if the current position does not start a derived
        property (i.e. the identifier is not followed by ``(``).  In that
        case the parser position is left unchanged.
        """
        # Derived property looks like: identifier LPAREN ...
        # A regular property looks like: identifier COLON ...
        # Peek ahead: if the token after the identifier is '(' it's derived.
        if self.pos + 1 < len(self.tokens) and self.tokens[self.pos + 1].type == TokenType.LPAREN:
            return self._parse_derived_property()
        return None

    def _parse_derived_property(self) -> QualifiedProperty:
        """Parse ``fullName() {$this.firstName + ' ' + $this.lastName}: String[1];``."""
        start = self._current()
        name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.LPAREN)
        # For now we support zero-arg derived properties (no parameters)
        self._expect(TokenType.RPAREN)

        # Body in braces
        self._expect(TokenType.LBRACE)
        body: list[ValueSpecification] = []
        while not self._at(TokenType.RBRACE, TokenType.EOF):
            body.append(self._parse_expression())
            self._match(TokenType.SEMICOLON)
        self._expect(TokenType.RBRACE)

        # Return type
        self._expect(TokenType.COLON)
        generic_type = self._parse_type_reference()
        multiplicity = self._parse_multiplicity()
        self._expect(TokenType.SEMICOLON)
        end = self.tokens[self.pos - 1]

        return QualifiedProperty(
            name=name,
            generic_type=generic_type,
            multiplicity=multiplicity,
            expression_sequence=body,
            source_information=self._src(start, end),
        )

    # -- Property ------------------------------------------------------------

    def _parse_property(self) -> Property:
        start = self._current()
        name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.COLON)
        generic_type = self._parse_type_reference()
        multiplicity = self._parse_multiplicity()
        self._expect(TokenType.SEMICOLON)
        end = self.tokens[self.pos - 1]
        return Property(
            name=name,
            generic_type=generic_type,
            multiplicity=multiplicity,
            source_information=self._src(start, end),
        )

    # -- Multiplicity --------------------------------------------------------

    def _parse_multiplicity(self) -> Multiplicity:
        self._expect(TokenType.LBRACKET)

        if self._match(TokenType.STAR):
            self._expect(TokenType.RBRACKET)
            return ZERO_MANY

        lower = int(self._expect(TokenType.INTEGER).value)

        if self._match(TokenType.DOTDOT):
            if self._match(TokenType.STAR):
                upper: int | None = None
            else:
                upper = int(self._expect(TokenType.INTEGER).value)
            self._expect(TokenType.RBRACKET)
            return Multiplicity(lower, upper)

        self._expect(TokenType.RBRACKET)
        return Multiplicity(lower, lower)

    # -- Type parameter (in class definition) ----------------------------------

    def _parse_type_parameter(self) -> TypeParameter:
        """Parse a type parameter like ``T`` or ``T extends Comparable``."""
        name = self._expect(TokenType.IDENTIFIER).value
        upper_bound: GenericType | None = None
        if self._match(TokenType.EXTENDS):
            upper_bound = self._parse_type_reference()
        return TypeParameter(name=name, upper_bound=upper_bound)

    # -- Type reference ------------------------------------------------------

    def _parse_type_reference(self) -> UnresolvedGenericType:
        name, _, _ = self._parse_qualified_name()
        type_args: list[GenericType] = []
        if self._match(TokenType.LT):
            type_args.append(self._parse_type_reference())
            while self._match(TokenType.COMMA):
                type_args.append(self._parse_type_reference())
            self._expect(TokenType.GT)
        return UnresolvedGenericType(type_path=name, type_arguments=type_args)

    # -- Enumeration ---------------------------------------------------------

    def _parse_enum(self) -> Enumeration:
        start = self._expect(TokenType.ENUM)

        # Stereotypes may appear after Enum keyword: Enum <<profile.st>> Name
        inline_stereotypes: list[StereotypePtr] = []
        if (
            self._at(TokenType.LT)
            and self.pos + 1 < len(self.tokens)
            and self.tokens[self.pos + 1].type == TokenType.LT
        ):
            inline_stereotypes = self._parse_stereotype_annotations()

        name, _, _ = self._parse_qualified_name()
        self._expect(TokenType.LBRACE)

        values: list[EnumValue] = []
        if not self._at(TokenType.RBRACE):
            val_name = self._expect(TokenType.IDENTIFIER).value
            values.append(EnumValue(name=val_name))
            while self._match(TokenType.COMMA):
                if self._at(TokenType.RBRACE):
                    break
                val_name = self._expect(TokenType.IDENTIFIER).value
                values.append(EnumValue(name=val_name))

        end = self._expect(TokenType.RBRACE)

        simple_name, _ = _split_name(name)
        enum = Enumeration(
            name=simple_name,
            values=values,
            source_information=self._src(start, end),
        )
        enum._full_path = name  # type: ignore[attr-defined]
        if inline_stereotypes:
            enum.stereotypes = inline_stereotypes
        for v in values:
            v.owner = enum
        return enum

    # -- Function definition -------------------------------------------------

    def _parse_function(self) -> ConcreteFunctionDefinition:
        start = self._expect(TokenType.FUNCTION)
        name, _, _ = self._parse_qualified_name()
        self._expect(TokenType.LPAREN)

        params: list[VariableExpression] = []
        if not self._at(TokenType.RPAREN):
            params.append(self._parse_function_param())
            while self._match(TokenType.COMMA):
                params.append(self._parse_function_param())

        self._expect(TokenType.RPAREN)
        self._expect(TokenType.COLON)
        return_type = self._parse_type_reference()
        return_mult = self._parse_multiplicity()

        self._expect(TokenType.LBRACE)
        body: list[ValueSpecification] = []
        while not self._at(TokenType.RBRACE, TokenType.EOF):
            expr = self._parse_expression()
            body.append(expr)
            self._match(TokenType.SEMICOLON)
        end = self._expect(TokenType.RBRACE)

        simple_name, _ = _split_name(name)
        func_type = FunctionType(
            parameters=params,
            return_type=return_type,
            return_multiplicity=return_mult,
        )
        func = ConcreteFunctionDefinition(
            name=simple_name,
            function_type=func_type,
            expression_sequence=body,
            source_information=self._src(start, end),
        )
        func._full_path = name  # type: ignore[attr-defined]
        return func

    def _parse_function_param(self) -> VariableExpression:
        start = self._current()
        name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.COLON)
        gen_type = self._parse_type_reference()
        mult = self._parse_multiplicity()
        return VariableExpression(
            name=name,
            generic_type=gen_type,
            multiplicity=mult,
            source_information=self._src(start),
        )

    # -- Association ---------------------------------------------------------

    def _parse_association(self) -> Association:
        start = self._expect(TokenType.ASSOCIATION)
        name, _, _ = self._parse_qualified_name()
        self._expect(TokenType.LBRACE)

        properties: list[Property] = []
        while not self._at(TokenType.RBRACE, TokenType.EOF):
            properties.append(self._parse_property())

        end = self._expect(TokenType.RBRACE)

        simple_name, _ = _split_name(name)
        assoc = Association(
            name=simple_name,
            properties=properties,
            source_information=self._src(start, end),
        )
        assoc._full_path = name  # type: ignore[attr-defined]
        return assoc

    # -- Profile -------------------------------------------------------------

    def _parse_profile(self) -> Profile:
        start = self._expect(TokenType.PROFILE)
        name, _, _ = self._parse_qualified_name()
        self._expect(TokenType.LBRACE)

        stereotypes: list[Stereotype] = []
        tags: list[Tag] = []

        while not self._at(TokenType.RBRACE, TokenType.EOF):
            kw = self._expect(TokenType.IDENTIFIER).value
            self._expect(TokenType.COLON)
            self._expect(TokenType.LBRACKET)

            if kw == "stereotypes":
                if not self._at(TokenType.RBRACKET):
                    stereotypes.append(Stereotype(value=self._expect(TokenType.IDENTIFIER).value))
                    while self._match(TokenType.COMMA):
                        if self._at(TokenType.RBRACKET):
                            break
                        stereotypes.append(Stereotype(value=self._expect(TokenType.IDENTIFIER).value))
            elif kw == "tags":
                if not self._at(TokenType.RBRACKET):
                    tags.append(Tag(value=self._expect(TokenType.IDENTIFIER).value))
                    while self._match(TokenType.COMMA):
                        if self._at(TokenType.RBRACKET):
                            break
                        tags.append(Tag(value=self._expect(TokenType.IDENTIFIER).value))
            else:
                raise ParseError(f"Unexpected profile member: {kw}", self._current())

            self._expect(TokenType.RBRACKET)
            self._expect(TokenType.SEMICOLON)

        end = self._expect(TokenType.RBRACE)

        simple_name, _ = _split_name(name)
        profile = Profile(
            name=simple_name,
            stereotypes=stereotypes,
            tags=tags,
            source_information=self._src(start, end),
        )
        profile._full_path = name  # type: ignore[attr-defined]
        for s in stereotypes:
            s.owner = profile
        for t in tags:
            t.owner = profile
        return profile

    # -- Service ---------------------------------------------------------------

    def _parse_service(self) -> Service:
        """Parse a Service definition."""
        start = self._expect(TokenType.SERVICE)
        name, _, _ = self._parse_qualified_name()
        self._expect(TokenType.LBRACE)

        pattern = ""
        documentation = ""
        execution: ServiceExecution = ServiceExecution()
        parameters: list[ServiceParameter] = []

        while not self._at(TokenType.RBRACE, TokenType.EOF):
            key = self._expect_identifier_like().value

            if key == "pattern":
                self._expect(TokenType.COLON)
                pattern = self._expect(TokenType.STRING).value
                self._expect(TokenType.SEMICOLON)

            elif key == "documentation":
                self._expect(TokenType.COLON)
                documentation = self._expect(TokenType.STRING).value
                self._expect(TokenType.SEMICOLON)

            elif key == "execution":
                self._expect(TokenType.COLON)
                execution = self._parse_service_execution()

            elif key == "parameters":
                self._expect(TokenType.COLON)
                self._expect(TokenType.LBRACE)
                while not self._at(TokenType.RBRACE, TokenType.EOF):
                    parameters.append(self._parse_service_parameter())
                self._expect(TokenType.RBRACE)

            else:
                raise ParseError(f"Unexpected service member: {key}", self._current())

        end = self._expect(TokenType.RBRACE)

        simple_name, _ = _split_name(name)
        svc = Service(
            name=simple_name,
            pattern=pattern,
            parameters=parameters,
            execution=execution,
            documentation=documentation,
            source_information=self._src(start, end),
        )
        svc._full_path = name  # type: ignore[attr-defined]
        return svc

    def _parse_service_execution(self) -> ServiceExecution:
        """Parse the execution block (Single or Multi)."""
        exec_type = self._expect_identifier_like().value
        self._expect(TokenType.LBRACE)

        if exec_type == "Single":
            function_path = ""
            mapping_path = ""
            runtime_path = ""
            while not self._at(TokenType.RBRACE, TokenType.EOF):
                key = self._expect_identifier_like().value
                self._expect(TokenType.COLON)
                if key in ("function", "query"):
                    function_path, _, _ = self._parse_qualified_name()
                    # Skip optional return type: ():ReturnType[mult]
                    if self._at(TokenType.LPAREN):
                        self._advance()
                        self._expect(TokenType.RPAREN)
                    if self._at(TokenType.COLON):
                        self._advance()
                        self._parse_type_reference()
                        if self._at(TokenType.LBRACKET):
                            self._parse_multiplicity()
                    self._expect(TokenType.SEMICOLON)
                elif key == "mapping":
                    mapping_path, _, _ = self._parse_qualified_name()
                    self._expect(TokenType.SEMICOLON)
                elif key == "runtime":
                    runtime_path, _, _ = self._parse_qualified_name()
                    self._expect(TokenType.SEMICOLON)
                else:
                    raise ParseError(f"Unexpected execution member: {key}", self._current())
            self._expect(TokenType.RBRACE)
            return PureSingleExecution(
                function_path=function_path,
                mapping_path=mapping_path,
                runtime_path=runtime_path,
            )

        elif exec_type == "Multi":
            function_path = ""
            execution_key = ""
            keyed_executions: list[KeyedExecution] = []
            while not self._at(TokenType.RBRACE, TokenType.EOF):
                key = self._expect_identifier_like().value
                self._expect(TokenType.COLON)
                if key == "function":
                    function_path, _, _ = self._parse_qualified_name()
                    self._expect(TokenType.SEMICOLON)
                elif key == "key":
                    execution_key = self._expect_identifier_like().value
                    self._expect(TokenType.SEMICOLON)
                elif key == "executions":
                    self._expect(TokenType.LBRACE)
                    while not self._at(TokenType.RBRACE, TokenType.EOF):
                        keyed_executions.append(self._parse_keyed_execution())
                    self._expect(TokenType.RBRACE)
                else:
                    raise ParseError(
                        f"Unexpected multi-execution member: {key}",
                        self._current(),
                    )
            self._expect(TokenType.RBRACE)
            return PureMultiExecution(
                function_path=function_path,
                execution_key=execution_key,
                executions=keyed_executions,
            )

        else:
            raise ParseError(f"Unknown execution type: {exec_type}", self._current())

    def _parse_keyed_execution(self) -> KeyedExecution:
        """Parse a single keyed execution entry."""
        key_value = self._expect_identifier_like().value
        self._expect(TokenType.COLON)
        self._expect(TokenType.LBRACE)
        mapping_path = ""
        runtime_path = ""
        while not self._at(TokenType.RBRACE, TokenType.EOF):
            member = self._expect_identifier_like().value
            self._expect(TokenType.COLON)
            if member == "mapping":
                mapping_path, _, _ = self._parse_qualified_name()
                self._expect(TokenType.SEMICOLON)
            elif member == "runtime":
                runtime_path, _, _ = self._parse_qualified_name()
                self._expect(TokenType.SEMICOLON)
            else:
                raise ParseError(
                    f"Unexpected keyed execution member: {member}",
                    self._current(),
                )
        self._expect(TokenType.RBRACE)
        return KeyedExecution(
            key=key_value,
            mapping_path=mapping_path,
            runtime_path=runtime_path,
        )

    def _parse_service_parameter(self) -> ServiceParameter:
        """Parse ``ticker: String[1];``."""
        name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.COLON)
        type_ref = self._parse_type_reference()
        mult = self._parse_multiplicity()
        self._expect(TokenType.SEMICOLON)
        return ServiceParameter(
            name=name,
            type=type_ref,
            multiplicity=mult,
        )

    # -- Expressions (Pratt-style precedence climbing) -----------------------

    def _parse_expression(self) -> ValueSpecification:
        return self._parse_or()

    def _parse_or(self) -> ValueSpecification:
        left = self._parse_and()
        while self._match(TokenType.OR):
            right = self._parse_and()
            left = FunctionExpression(
                function_name="or",
                parameter_values=[left, right],
                generic_type=_unresolved("Boolean"),
                multiplicity=PURE_ONE,
            )
        return left

    def _parse_and(self) -> ValueSpecification:
        left = self._parse_equality()
        while self._match(TokenType.AND):
            right = self._parse_equality()
            left = FunctionExpression(
                function_name="and",
                parameter_values=[left, right],
                generic_type=_unresolved("Boolean"),
                multiplicity=PURE_ONE,
            )
        return left

    def _parse_equality(self) -> ValueSpecification:
        left = self._parse_comparison()
        while self._at(TokenType.EQ, TokenType.NEQ):
            op = self._advance()
            right = self._parse_comparison()
            fn = "equal" if op.type == TokenType.EQ else "notEqual"
            left = FunctionExpression(
                function_name=fn,
                parameter_values=[left, right],
                generic_type=_unresolved("Boolean"),
                multiplicity=PURE_ONE,
            )
        return left

    def _parse_comparison(self) -> ValueSpecification:
        left = self._parse_additive()
        while self._at(TokenType.LT, TokenType.GT, TokenType.LTE, TokenType.GTE):
            op = self._advance()
            right = self._parse_additive()
            fn_map = {
                TokenType.LT: "lessThan",
                TokenType.GT: "greaterThan",
                TokenType.LTE: "lessThanEqual",
                TokenType.GTE: "greaterThanEqual",
            }
            left = FunctionExpression(
                function_name=fn_map[op.type],
                parameter_values=[left, right],
                generic_type=_unresolved("Boolean"),
                multiplicity=PURE_ONE,
            )
        return left

    def _parse_additive(self) -> ValueSpecification:
        left = self._parse_multiplicative()
        while self._at(TokenType.PLUS, TokenType.MINUS):
            op = self._advance()
            right = self._parse_multiplicative()
            fn = "plus" if op.type == TokenType.PLUS else "minus"
            left = FunctionExpression(
                function_name=fn,
                parameter_values=[left, right],
                generic_type=GenericType(),
                multiplicity=PURE_ONE,
            )
        return left

    def _parse_multiplicative(self) -> ValueSpecification:
        left = self._parse_unary()
        while self._at(TokenType.STAR, TokenType.SLASH):
            op = self._advance()
            right = self._parse_unary()
            fn = "times" if op.type == TokenType.STAR else "divide"
            left = FunctionExpression(
                function_name=fn,
                parameter_values=[left, right],
                generic_type=GenericType(),
                multiplicity=PURE_ONE,
            )
        return left

    def _parse_unary(self) -> ValueSpecification:
        if self._at(TokenType.NOT):
            self._advance()
            operand = self._parse_unary()
            return FunctionExpression(
                function_name="not",
                parameter_values=[operand],
                generic_type=_unresolved("Boolean"),
                multiplicity=PURE_ONE,
            )
        if self._at(TokenType.MINUS):
            self._advance()
            operand = self._parse_unary()
            return FunctionExpression(
                function_name="minus",
                parameter_values=[operand],
                generic_type=GenericType(),
                multiplicity=PURE_ONE,
            )
        return self._parse_postfix()

    def _parse_postfix(self) -> ValueSpecification:
        expr = self._parse_primary()

        while True:
            # Property access: expr.prop or method call: expr.func(args)
            if self._at(TokenType.DOT):
                self._advance()
                prop_name = self._expect(TokenType.IDENTIFIER).value
                if self._at(TokenType.LPAREN):
                    # Method call: expr.func(args)
                    self._advance()
                    args = self._parse_arg_list()
                    self._expect(TokenType.RPAREN)
                    expr = FunctionExpression(
                        function_name=prop_name,
                        parameter_values=[expr, *args],
                        generic_type=GenericType(),
                        multiplicity=PURE_ONE,
                    )
                else:
                    # Property access
                    expr = FunctionExpression(
                        function_name="property",
                        parameter_values=[
                            expr,
                            InstanceValue(
                                generic_type=_unresolved("String"),
                                multiplicity=PURE_ONE,
                                values=[prop_name],
                            ),
                        ],
                        generic_type=GenericType(),
                        multiplicity=PURE_ONE,
                        source_information=expr.source_information,
                    )
                    # Store property name for easy access
                    expr._property_name = prop_name  # type: ignore[attr-defined]
                continue

            # Arrow syntax: expr->func(args)
            if self._at(TokenType.ARROW):
                self._advance()
                func_name = self._expect(TokenType.IDENTIFIER).value
                self._expect(TokenType.LPAREN)
                args = self._parse_arg_list()
                self._expect(TokenType.RPAREN)
                expr = FunctionExpression(
                    function_name=func_name,
                    parameter_values=[expr, *args],
                    generic_type=GenericType(),
                    multiplicity=PURE_ONE,
                )
                continue

            break

        return expr

    def _parse_primary(self) -> ValueSpecification:
        tok = self._current()

        # Integer literal
        if tok.type == TokenType.INTEGER:
            self._advance()
            return InstanceValue(
                generic_type=_unresolved("Integer"),
                multiplicity=PURE_ONE,
                values=[int(tok.value)],
                source_information=self._src(tok),
            )

        # Float literal
        if tok.type == TokenType.FLOAT:
            self._advance()
            return InstanceValue(
                generic_type=_unresolved("Float"),
                multiplicity=PURE_ONE,
                values=[float(tok.value)],
                source_information=self._src(tok),
            )

        # String literal
        if tok.type == TokenType.STRING:
            self._advance()
            return InstanceValue(
                generic_type=_unresolved("String"),
                multiplicity=PURE_ONE,
                values=[tok.value],
                source_information=self._src(tok),
            )

        # Date literal: %2024-01-15 or %2024-01-15T10:30:00
        if tok.type == TokenType.DATE_LITERAL:
            self._advance()
            from datetime import date as _date
            from datetime import datetime as _datetime

            val_str = tok.value
            date_val: _date | _datetime
            if "T" in val_str:
                date_val = _datetime.fromisoformat(val_str)
                type_name = "DateTime"
            elif val_str.count("-") == 2:
                date_val = _date.fromisoformat(val_str)
                type_name = "StrictDate"
            elif val_str.count("-") == 1:
                # Year-month: 2024-06
                parts = val_str.split("-")
                date_val = _date(int(parts[0]), int(parts[1]), 1)
                date_val = _date(int(parts[0]), int(parts[1]), 1)  # store as first of month
                type_name = "Date"
            else:
                # Year only: 2024
                date_val = _date(int(val_str), 1, 1)
                type_name = "Date"
            return InstanceValue(
                generic_type=_unresolved(type_name),
                multiplicity=PURE_ONE,
                values=[date_val],
                source_information=self._src(tok),
            )

        # Boolean literals
        if tok.type in (TokenType.TRUE, TokenType.FALSE):
            self._advance()
            return InstanceValue(
                generic_type=_unresolved("Boolean"),
                multiplicity=PURE_ONE,
                values=[tok.type == TokenType.TRUE],
                source_information=self._src(tok),
            )

        # Variable reference $name
        if tok.type == TokenType.DOLLAR:
            self._advance()
            name_tok = self._expect(TokenType.IDENTIFIER)
            var = VariableExpression(
                name=name_tok.value,
                generic_type=GenericType(),
                multiplicity=PURE_ONE,
                source_information=self._src(tok, name_tok),
            )
            return var

        # Lambda: { params | body }
        if tok.type == TokenType.LBRACE:
            return self._parse_lambda()

        # Collection literal []
        if tok.type == TokenType.LBRACKET:
            self._advance()
            items: list[ValueSpecification] = []
            if not self._at(TokenType.RBRACKET):
                items.append(self._parse_expression())
                while self._match(TokenType.COMMA):
                    items.append(self._parse_expression())
            end = self._expect(TokenType.RBRACKET)
            return InstanceValue(
                generic_type=GenericType(),
                multiplicity=Multiplicity(len(items), len(items)),
                values=items,
                source_information=self._src(tok, end),
            )

        # Parenthesised expression
        if tok.type == TokenType.LPAREN:
            self._advance()
            expr = self._parse_expression()
            self._expect(TokenType.RPAREN)
            return expr

        # let expression
        if tok.type == TokenType.LET:
            return self._parse_let()

        # if expression
        if tok.type == TokenType.IF:
            return self._parse_if()

        # Caret-prefixed constructor: ^ClassName(prop=val, ...) or ^$var(prop=val, ...)
        if tok.type == TokenType.CARET:
            return self._parse_caret_constructor()

        # Pipe-prefixed lambda shorthand: |expr  (zero-param lambda)
        if tok.type == TokenType.PIPE:
            return self._parse_pipe_lambda()

        # Identifier — could be a function call or enum ref etc.
        if tok.type == TokenType.IDENTIFIER:
            return self._parse_identifier_expr()

        raise ParseError(f"Unexpected token in expression: {tok.type.name}", tok)

    def _parse_identifier_expr(self) -> ValueSpecification:
        """Parse an identifier that may be a function call ``f(args)``."""
        name, start, _ = self._parse_qualified_name()

        # Function call
        if self._at(TokenType.LPAREN):
            self._advance()
            args = self._parse_arg_list()
            end = self._expect(TokenType.RPAREN)
            return FunctionExpression(
                function_name=name,
                parameter_values=args,
                generic_type=GenericType(),
                multiplicity=PURE_ONE,
                source_information=self._src(start, end),
            )

        # Plain identifier reference — treat as an InstanceValue with the name
        return InstanceValue(
            generic_type=_unresolved(name),
            multiplicity=PURE_ONE,
            values=[name],
            source_information=self._src(start),
        )

    def _parse_arg_list(self) -> list[ValueSpecification]:
        args: list[ValueSpecification] = []
        if not self._at(TokenType.RPAREN):
            args.append(self._parse_expression())
            while self._match(TokenType.COMMA):
                args.append(self._parse_expression())
        return args

    def _parse_lambda(self) -> InstanceValue:
        """Parse ``{x | body}`` or ``{x: Type[1] | body}``."""
        start = self._expect(TokenType.LBRACE)

        # Determine if this is a lambda (look for | before })
        params: list[VariableExpression] = []
        # Save position in case we need to backtrack
        saved_pos = self.pos

        # Try to parse params then |
        try:
            trial_params = self._try_parse_lambda_params()
            if trial_params is not None:
                params = trial_params
            else:
                # Not a lambda — just a block expression
                self.pos = saved_pos
        except ParseError:
            self.pos = saved_pos

        body: list[ValueSpecification] = []
        while not self._at(TokenType.RBRACE, TokenType.EOF):
            body.append(self._parse_expression())
            self._match(TokenType.SEMICOLON)

        end = self._expect(TokenType.RBRACE)

        func_type = FunctionType(
            parameters=params,
            return_type=GenericType(),
            return_multiplicity=PURE_ONE,
        )
        lam = LambdaFunction(
            function_type=func_type,
            expression_sequence=body,
            source_information=self._src(start, end),
        )
        return InstanceValue(
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            values=[lam],
            source_information=self._src(start, end),
        )

    def _try_parse_lambda_params(self) -> list[VariableExpression] | None:
        """Try to parse lambda parameters followed by ``|``.

        Returns the parameter list on success, or *None* if this does not
        look like a lambda parameter list. May raise ParseError if it
        started to look like one but failed.
        """
        params: list[VariableExpression] = []

        # First param name
        if not self._at(TokenType.IDENTIFIER):
            return None

        first_tok = self._current()
        name = self._advance().value

        # Typed param? name: Type[mult]
        if self._at(TokenType.COLON):
            self._advance()
            gen_type = self._parse_type_reference()
            mult = self._parse_multiplicity()
            params.append(
                VariableExpression(
                    name=name,
                    generic_type=gen_type,
                    multiplicity=mult,
                    source_information=self._src(first_tok),
                )
            )
        else:
            params.append(
                VariableExpression(
                    name=name,
                    generic_type=GenericType(),
                    multiplicity=PURE_ONE,
                    source_information=self._src(first_tok),
                )
            )

        # More params?
        while self._match(TokenType.COMMA):
            ptok = self._current()
            pname = self._expect(TokenType.IDENTIFIER).value
            if self._at(TokenType.COLON):
                self._advance()
                gen_type = self._parse_type_reference()
                mult = self._parse_multiplicity()
                params.append(
                    VariableExpression(
                        name=pname,
                        generic_type=gen_type,
                        multiplicity=mult,
                        source_information=self._src(ptok),
                    )
                )
            else:
                params.append(
                    VariableExpression(
                        name=pname,
                        generic_type=GenericType(),
                        multiplicity=PURE_ONE,
                        source_information=self._src(ptok),
                    )
                )

        if not self._match(TokenType.PIPE):
            return None

        return params

    def _parse_caret_constructor(self) -> ValueSpecification:
        """Parse ``^ClassName(prop=val, ...)`` or ``^$var(prop=val, ...)`` for copy."""
        start = self._expect(TokenType.CARET)

        # Check for copy syntax: ^$variable(overrides...)
        if self._at(TokenType.DOLLAR):
            self._advance()
            var_name = self._expect(TokenType.IDENTIFIER).value
            var_ref = VariableExpression(
                name=var_name,
                generic_type=GenericType(),
                multiplicity=PURE_ONE,
            )
            # Parse property overrides
            self._expect(TokenType.LPAREN)
            overrides: list[ValueSpecification] = []
            if not self._at(TokenType.RPAREN):
                while True:
                    pname = self._expect(TokenType.IDENTIFIER).value
                    self._expect(TokenType.ASSIGN)
                    pval = self._parse_expression()
                    # Wrap as a tuple-like pair
                    pair = InstanceValue(
                        generic_type=GenericType(),
                        multiplicity=PURE_ONE,
                        values=[(pname, pval)],
                    )
                    overrides.append(pair)
                    if not self._match(TokenType.COMMA):
                        break
            self._expect(TokenType.RPAREN)
            return FunctionExpression(
                function_name="copy",
                parameter_values=[var_ref, *overrides],
                generic_type=GenericType(),
                multiplicity=PURE_ONE,
                source_information=self._src(start),
            )

        # Regular constructor: ^ClassName(prop=val, ...)
        class_name, _, _ = self._parse_qualified_name()
        self._expect(TokenType.LPAREN)

        # Parse property assignments: name=value, ...
        prop_pairs: list[tuple[str, ValueSpecification]] = []
        if not self._at(TokenType.RPAREN):
            while True:
                pname = self._expect(TokenType.IDENTIFIER).value
                self._expect(TokenType.ASSIGN)
                pval = self._parse_expression()
                prop_pairs.append((pname, pval))
                if not self._match(TokenType.COMMA):
                    break

        end = self._expect(TokenType.RPAREN)

        # Build a new(...) function call:
        # new(ClassName, prop_dict)
        props_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            values=[dict(prop_pairs)],
        )
        return FunctionExpression(
            function_name="new",
            parameter_values=[
                InstanceValue(
                    generic_type=_unresolved(class_name),
                    multiplicity=PURE_ONE,
                    values=[class_name],
                ),
                props_iv,
            ],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            source_information=self._src(start, end),
        )

    def _parse_pipe_lambda(self) -> InstanceValue:
        """Parse ``|expr`` — a zero-parameter lambda shorthand."""
        start = self._expect(TokenType.PIPE)
        body = self._parse_expression()
        end = self.tokens[self.pos - 1]

        func_type = FunctionType(
            parameters=[],
            return_type=GenericType(),
            return_multiplicity=PURE_ONE,
        )
        lam = LambdaFunction(
            function_type=func_type,
            expression_sequence=[body],
            source_information=self._src(start, end),
        )
        return InstanceValue(
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            values=[lam],
            source_information=self._src(start, end),
        )

    def _parse_let(self) -> ValueSpecification:
        start = self._expect(TokenType.LET)
        name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.ASSIGN)
        value = self._parse_expression()
        return FunctionExpression(
            function_name="letFunction",
            parameter_values=[
                InstanceValue(
                    generic_type=_unresolved("String"),
                    multiplicity=PURE_ONE,
                    values=[name],
                ),
                value,
            ],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            source_information=self._src(start),
        )

    def _parse_if(self) -> ValueSpecification:
        """Parse ``if(condition, |thenExpr, |elseExpr)``."""
        start = self._expect(TokenType.IF)
        self._expect(TokenType.LPAREN)
        condition = self._parse_expression()
        self._expect(TokenType.COMMA)
        then_lambda = self._parse_expression()
        self._expect(TokenType.COMMA)
        else_lambda = self._parse_expression()
        self._expect(TokenType.RPAREN)
        return FunctionExpression(
            function_name="if",
            parameter_values=[condition, then_lambda, else_lambda],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            source_information=self._src(start),
        )

    # -- Mapping ---------------------------------------------------------------

    def _parse_mapping(self) -> Mapping:
        start = self._expect(TokenType.MAPPING)
        name, _, _ = self._parse_qualified_name()
        self._expect(TokenType.LPAREN)
        class_mappings: list[ClassMapping] = []
        association_mappings: list[AssociationMapping] = []
        while not self._at(TokenType.RPAREN, TokenType.EOF):
            # Peek to see if this is an association mapping
            saved = self.pos
            try:
                cm = self._parse_class_mapping()
                class_mappings.append(cm)
            except ParseError:
                self.pos = saved
                am = self._parse_association_mapping()
                association_mappings.append(am)
        end = self._expect(TokenType.RPAREN)
        simple_name, _ = _split_name(name)
        mapping = Mapping(
            name=simple_name,
            class_mappings=class_mappings,
            association_mappings=association_mappings,
            source_information=self._src(start, end),
        )
        mapping._full_path = name  # type: ignore[attr-defined]
        return mapping

    def _parse_association_mapping(self) -> AssociationMapping:
        """Parse an association mapping: ``AssocName: Relational { prop: [db]tbl.col, ... }``."""
        start = self._current()
        assoc_name, _, _ = self._parse_qualified_name()
        self._expect(TokenType.COLON)
        # Mapping type (Relational, etc.)
        if self._at(TokenType.RELATIONAL):
            self._advance()
        else:
            self._expect(TokenType.IDENTIFIER)  # other mapping types
        self._expect(TokenType.LBRACE)
        property_mappings: list[PropertyMapping] = []
        while not self._at(TokenType.RBRACE, TokenType.EOF):
            pm = self._parse_property_mapping()
            property_mappings.append(pm)
            self._match(TokenType.COMMA)
        end = self._expect(TokenType.RBRACE)
        return AssociationMapping(
            association=_unresolved(assoc_name),
            property_mappings=property_mappings,
            source_information=self._src(start, end),
        )

    def _parse_class_mapping(self) -> ClassMapping:
        start = self._current()
        class_name, _, _ = self._parse_qualified_name()
        self._expect(TokenType.COLON)
        if self._at(TokenType.RELATIONAL):
            self._advance()
            return self._parse_relational_class_mapping(class_name, start)
        mapping_type = self._expect(TokenType.IDENTIFIER).value
        raise ParseError(f"Unsupported mapping type: {mapping_type}", self._current())

    def _parse_relational_class_mapping(self, class_name: str, start: Token) -> RelationalClassMapping:
        self._expect(TokenType.LBRACE)
        table_name = ""
        schema_name = ""
        property_mappings: list[PropertyMapping] = []
        if self._at(TokenType.TILDE):
            self._advance()
            directive = self._expect(TokenType.IDENTIFIER).value
            if directive != "mainTable":
                raise ParseError(f"Expected 'mainTable' after ~, got '{directive}'", self._current())
            if self._at(TokenType.LBRACKET):
                self._advance()
                schema_name = self._expect(TokenType.IDENTIFIER).value
                self._expect(TokenType.RBRACKET)
            table_name = self._expect(TokenType.IDENTIFIER).value
            if self._at(TokenType.DOT) and schema_name == "":
                self._advance()
                schema_name = table_name
                table_name = self._expect(TokenType.IDENTIFIER).value
        while not self._at(TokenType.RBRACE, TokenType.EOF):
            pm = self._parse_property_mapping()
            property_mappings.append(pm)
            self._match(TokenType.COMMA)
        end = self._expect(TokenType.RBRACE)
        target = _unresolved(class_name)
        return RelationalClassMapping(
            target_class=target,
            mapping_class="Relational",
            table_name=table_name,
            schema_name=schema_name,
            property_mappings=property_mappings,
            source_information=self._src(start, end),
        )

    def _parse_property_mapping(self) -> PropertyMapping:
        prop_name = self._expect(TokenType.IDENTIFIER).value
        self._expect(TokenType.COLON)
        # Skip optional [db] database reference
        if self._at(TokenType.LBRACKET):
            self._advance()
            while not self._at(TokenType.RBRACKET, TokenType.EOF):
                self._advance()
            self._expect(TokenType.RBRACKET)
        first = self._expect(TokenType.IDENTIFIER).value
        if self._match(TokenType.DOT):
            column_name = self._expect(TokenType.IDENTIFIER).value
        else:
            column_name = first
        return PropertyMapping(property_name=prop_name, column_name=column_name)


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------


def _split_name(qualified_name: str) -> tuple[str, str]:
    """Split ``'a::b::Foo'`` into ``('Foo', 'a::b')``."""
    parts = qualified_name.split("::")
    return parts[-1], "::".join(parts[:-1])


def parse_pure(source: str, source_id: str = "<input>") -> list[PackageableElement | ImportStatement]:
    """Convenience: lex + parse Pure source text."""
    tokens = tokenize(source, source_id)
    parser = Parser(tokens, source_id)
    return parser.parse()
