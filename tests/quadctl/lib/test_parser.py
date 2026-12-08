import pytest

from quadctl.lib.parser import Action, parse_itemize, parse_itemize_lines
from tests.quadctl.lib.helpers import RsyncChange, RsyncFileType


def test_parse_itemize_no_content():
    """line has no content"""
    assert parse_itemize("") is None


@pytest.mark.parametrize("ftype", ("d", "L", "D", "S"))
def test_parse_itemize_non_file_change_ignored(ftype: RsyncFileType):
    """directory changes are ignored"""
    assert parse_itemize(RsyncChange().itemize("foo", ftype=ftype)) is None


def test_parse_itemize_handle_deletion():
    """any deleting change are parsed"""
    assert parse_itemize(RsyncChange().itemize("foo", deletion=True)) == (
        Action.DELETED,
        "foo",
    )


def test_parse_itemize_new_file():
    """file creation detected"""
    assert parse_itemize(RsyncChange().itemize("foo")) == (Action.ADDED, "foo")


def test_parse_itemize_change_file():
    """file change detected"""
    assert parse_itemize(RsyncChange(ctime=True).itemize("foo")) == (
        Action.CHANGED,
        "foo",
    )


@pytest.mark.parametrize("suffix", ("", "foo/", " "))
def test_unparsable_file_change_ignored(suffix: str):
    assert parse_itemize(RsyncChange(ctime=True).itemize(suffix)) is None


def test_parse_itemize_lines_ignores_null():
    """parsed lines that returns None not in output"""
    assert parse_itemize_lines(
        (
            RsyncChange(group=True).itemize("foo", ftype="d"),
            RsyncChange(owner=True).itemize("bar"),
            RsyncChange().itemize("baz", deletion=True),
            "",
        )
    ) == [(Action.CHANGED, "bar"), (Action.DELETED, "baz")]
