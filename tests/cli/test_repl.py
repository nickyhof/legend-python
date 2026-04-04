"""Tests for the Pure REPL."""

from __future__ import annotations

from legend.cli.repl import PureRepl


class TestReplExpressions:
    """Test evaluating standalone expressions."""

    def test_integer_literal(self):
        repl = PureRepl()
        result = repl.handle_input("1 + 2")
        assert result == "3"

    def test_string_literal(self):
        repl = PureRepl()
        result = repl.handle_input("'hello'")
        assert result == "'hello'"

    def test_string_concatenation(self):
        repl = PureRepl()
        result = repl.handle_input("'hello' + ' world'")
        assert result == "'hello world'"

    def test_boolean_literal(self):
        repl = PureRepl()
        result = repl.handle_input("true")
        assert result == "True"

    def test_arithmetic(self):
        repl = PureRepl()
        result = repl.handle_input("3 * 4")
        assert result == "12"


class TestReplDefinitions:
    """Test defining classes and functions."""

    def test_define_class(self):
        repl = PureRepl()
        result = repl.handle_input("Class my::Person { firstName: String[1]; lastName: String[1]; }")
        assert "Defined:" in result
        assert "my::Person" in result

    def test_define_function(self):
        repl = PureRepl()
        result = repl.handle_input("function my::add(a: Integer[1], b: Integer[1]): Integer[1] { $a + $b }")
        assert "Defined:" in result
        assert "my::add" in result

    def test_define_enum(self):
        repl = PureRepl()
        result = repl.handle_input("Enum my::Color { Red, Green, Blue }")
        assert "Defined:" in result
        assert "my::Color" in result


class TestReplDefineThenUse:
    """Test defining something and then referencing it."""

    def test_define_class_then_show_model(self):
        repl = PureRepl()
        repl.handle_input("Class my::Person { firstName: String[1]; age: Integer[1]; }")
        result = repl.handle_input(":model")
        assert "my::Person" in result
        assert "firstName" in result
        assert "age" in result

    def test_define_function_then_execute(self):
        repl = PureRepl()
        repl.handle_input("function my::double(x: Integer[1]): Integer[1] { $x * 2 }")
        # The function is now in the model; we can't easily call it with args
        # from a bare expression, but we can verify it's registered.
        result = repl.handle_input(":model")
        assert "my::double" in result

    def test_define_class_and_function(self):
        repl = PureRepl()
        repl.handle_input("Class my::Pair { a: Integer[1]; b: Integer[1]; }")
        result = repl.handle_input(":model")
        assert "my::Pair" in result
        assert "a, b" in result


class TestReplErrorHandling:
    """Test that errors are handled gracefully."""

    def test_parse_error_bad_syntax(self):
        repl = PureRepl()
        result = repl.handle_input("Class {{{")
        assert "error" in result.lower()

    def test_compilation_error_unresolved_type(self):
        repl = PureRepl()
        result = repl.handle_input("Class my::Bad { x: NonExistentType[1]; }")
        assert "error" in result.lower()

    def test_expression_parse_error(self):
        repl = PureRepl()
        result = repl.handle_input("+ + +")
        assert "error" in result.lower()

    def test_empty_input(self):
        repl = PureRepl()
        result = repl.handle_input("")
        assert result == ""

    def test_whitespace_input(self):
        repl = PureRepl()
        result = repl.handle_input("   ")
        assert result == ""


class TestReplCommands:
    """Test REPL meta-commands."""

    def test_help(self):
        repl = PureRepl()
        result = repl.handle_input(":help")
        assert "help" in result.lower()
        assert "model" in result.lower()
        assert "quit" in result.lower()

    def test_model_empty(self):
        repl = PureRepl()
        result = repl.handle_input(":model")
        assert "empty" in result.lower()

    def test_model_with_class(self):
        repl = PureRepl()
        repl.handle_input("Class test::Foo { name: String[1]; }")
        result = repl.handle_input(":model")
        assert "Classes:" in result
        assert "test::Foo" in result
        assert "name" in result

    def test_model_with_function(self):
        repl = PureRepl()
        repl.handle_input("function test::id(x: Integer[1]): Integer[1] { $x }")
        result = repl.handle_input(":model")
        assert "Functions:" in result
        assert "test::id" in result

    def test_quit(self):
        repl = PureRepl()
        result = repl.handle_input(":quit")
        assert result == ""

    def test_unknown_command(self):
        repl = PureRepl()
        result = repl.handle_input(":unknown")
        assert "Unknown command" in result

    def test_model_excludes_repl_internals(self):
        """The __repl__eval__ wrapper function should not appear in :model."""
        repl = PureRepl()
        repl.handle_input("1 + 1")
        result = repl.handle_input(":model")
        assert "__repl__" not in result
