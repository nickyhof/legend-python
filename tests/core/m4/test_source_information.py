from legend.core.m4 import SourceInformation


def test_source_information_str():
    si = SourceInformation("test.pure", 1, 0, 5, 10)
    assert str(si) == "test.pure:1:0-5:10"


def test_source_information_frozen():
    si = SourceInformation("test.pure", 1, 0, 5, 10)
    try:
        si.start_line = 2  # type: ignore[misc]
        assert False, "Should not allow mutation"
    except AttributeError:
        pass
