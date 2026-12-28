#!/usr/bin/env python3
#
# Copyright (c) 2018-2026 The Khronos Group Inc.
#
# SPDX-License-Identifier: Apache-2.0

"""
test_check_markup.py - Unit tests for check_markup.py.
"""

from pathlib import Path
import re
import pytest

from check_markup import (
    SourceFile,
    find_default_sources,
    find_matches,
    get_all_checks,
    load_sources,
    run_checks,
)


@pytest.fixture(name="all_checks", scope="module")
def fixture_all_checks():
    return get_all_checks()


def test_all_checks_from_script_are_valid(all_checks):
    """Verify that every check provided by check_markup.py compiles and has a description."""
    assert len(all_checks) > 0
    for check in all_checks:
        assert check.pattern, "Check has empty pattern"
        assert check.description, "Check has empty description"
        # Compile without error
        rx = re.compile(check.pattern, re.MULTILINE)
        assert rx is not None


@pytest.mark.parametrize(
    "invalid_sample",
    [
        # "f" markup
        "flink:XrCreateInstance",
        "fname:XrCreateInstance",
        "ftext:XrCreateInstance",
        # "s" markup
        "slink:xrInstanceCreateInfo",
        "sname:xrInstanceCreateInfo",
        "stext:xrInstanceCreateInfo",
        # "e" markup
        "elink:xrResult",
        "elink:xRResult",
        "elink:Xrresult",
        "elink:Xr_result",
        "ename:xr_foo",
        "ename:Xr_foo",
        "ename:XRfoo",
        "ename:XR_foo",
        "etext:xr_foo",
        "etext:XRfoo",
        # "p" markup
        "pname:xrParam",
        "pname:XrParam",
        "ptext:xrParam",
        "plink:instance",
        # "d" markup
        "dlink:xr_foo",
        "dlink:Xr_foo",
        "dlink:XRfoo",
        "dlink:XR_foo",
        "dname:xr_foo",
        "dname:XR_foo",
        # XR_ERROR_ markup
        "slink:XR_ERROR_VALIDATION_FAILURE",
        "elink:XR_ERROR_VALIDATION_FAILURE",
        "pname:XR_ERROR_VALIDATION_FAILURE",
        "code:XR_ERROR_VALIDATION_FAILURE",
        # Trailing backtick
        "slink:XrInstance`",
        "code:NULL`",
        "`code:NULL`",
        # Scope colon typo
        "slink:XrInstance:pname:member",
        "flink:xrCreateInstance:pname:createInfo",
        # Capitalization / Spelling
        "OpenXr",
        "openXr",
        "don’t",
        "user’s",
        "See Github for code",
        "See github for code",
        "Github at start",
        "behaviour",
        "Behaviour",
        # Directives
        "include::chapters/foo.adoc",
        "include::chapters/foo.adoc[tag=bar",
        "ifdef::SOME_EXTENSION",
        "ifndef::SOME_EXTENSION",
        "endif::SOME_EXTENSION",
        # Double colon
        "slink::XrInstance",
        "code::NULL",
        "basetpe:XrFlags64",
        # Style guide 5.1.6
        "compile-time",
        "Compile-time",
        "colorspace",
        "doublebuffer",
        "double buffer",
        "Double buffer",
        "entrypoint",
        "entry-point",
        "mip-map",
        "mip map",
        "swap-chain",
        "swap chain",
        "pre-condition",
        "compositor layer",
        "compositor\nlayer",
        "multiprojection",
        "multi-projection",
        "`NULL`",
        # Typos
        "the the",
        "the\nthe",
        "and and",
        "and\nand",
        "TODO",
        "TODO: fix something",
        "todo(fix): not an issue number",
        "in 2d space",
        "in 3d space",
        "e.g.,",
        "i.e.,",
        "ie",
        "eg",
        # Phrasing
        "The function flink:xrCreateInstance",
        "The structure slink:XrInstance",
        "slink:XrInstance struct",
        "The slink:XrInstance is defined as",
        "The flink:xrCreateInstance is defined as",
        ":may",
        ":must",
        "structure is defined as follows",
        "structure is defined as\nfollows",
        "function is defined as follows",
        "an extension-specific structure",
        "pname:type is the type of this struct",
        # "a" vs "an"
        "a slink:XrInstance",
        "a flink:xrCreateInstance",
        "a elink:XrResult",
        "a\nslink:XrInstance",
        "a basetype:XrFlags64",
        "a\nbasetype:XrDuration",
        # Deprecated includes
        "include::../meta/foo.adoc[]",
        "include::../../../../generated/api/foo.adoc[]",
        "include::{INCS-VAR}/api/foo.adoc[]",
        # Contractions
        "don't",
        "can't",
        "shouldn't",
    ],
)
def test_detects_invalid_markup(all_checks, invalid_sample):
    """Run all checks directly from the script against invalid text samples."""
    src = SourceFile("test.adoc", invalid_sample)
    matches = find_matches([src], all_checks)
    assert len(matches) > 0, f"Expected violations for {invalid_sample!r}, but none were found."


@pytest.mark.parametrize(
    "valid_sample",
    [
        "flink:xrCreateInstance",
        "slink:XrInstanceCreateInfo",
        "elink:XrResult",
        "ename:XR_SUCCESS",
        "ename:VK_FORMAT_R8G8B8A8_SRGB",
        "pname:instance",
        "dlink:XR_CURRENT_API_VERSION",
        "dlink:XRAPI_ATTR",
        "ename:XR_ERROR_VALIDATION_FAILURE",
        "etext:XR_ERROR_VALIDATION_FAILURE",
        "slink:XrInstance",
        "code:NULL",
        "slink:XrInstance::pname:member",
        "OpenXR",
        "openxr",
        "user's",
        "GitHub",
        "https://github.com/KhronosGroup/OpenXR-Docs",
        "include::chapters/foo.adoc[]",
        "include::chapters/foo.adoc[tag=bar]",
        "ifdef::SOME_EXTENSION[]",
        "ifndef::SOME_EXTENSION[]",
        "endif::[]",
        "compile time",
        "color space",
        "double-buffer",
        "entry point",
        "mipmap",
        "swapchain",
        "preexisting",
        "composition layer",
        "projection",
        "NULL",
        "the other the",
        "and then and",
        "TODO(i/1234): add feature",
        "2D",
        "0x2d",
        "e.g. for example",
        "i.e. that is",
        "The flink:xrCreateInstance function",
        "The slink:XrInstance structure",
        "slink:XrInstance structure",
        "The slink:XrInstance structure is defined as:",
        "may:",
        "must:",
        "structure is defined as:",
        "an slink:XrInstance",
        "an flink:xrCreateInstance",
        "an elink:XrResult",
        "data slink:XrInstance",
        "an basetype:XrFlags64",
        "a basetype:uint32_t",
        "schema basetype:XrFlags64",
        "do not",
        "cannot",
    ],
)
def test_accepts_valid_markup(all_checks, valid_sample):
    """Run all checks directly from the script against valid text samples."""
    src = SourceFile("test.adoc", valid_sample)
    matches = find_matches([src], all_checks)
    assert len(matches) == 0, f"Unexpected violation(s) for valid text {valid_sample!r}: {matches}"


def test_multiline_match_and_line_number(all_checks):
    """Verify that matches across multiple lines report correct line numbers and collapsed snippets."""
    text = "First line\nSecond compositor\nlayer line\nFourth line"
    src = SourceFile("doc.adoc", text)
    matches = find_matches([src], all_checks)
    compositor_matches = [m for m in matches if "compositor" in m.snippet.lower()]
    assert len(compositor_matches) == 1
    m = compositor_matches[0]
    assert m.line_no == 2
    assert m.snippet == "compositor layer"


def test_clean_source_passes_all_checks(all_checks):
    """Verify representative full-page valid OpenXR chapter text."""
    clean_adoc = """
= OpenXR Specification

The flink:xrCreateInstance function creates an slink:XrInstance handle.
The slink:XrInstanceCreateInfo structure is defined as:

include::{generated}/api/structs/XrInstanceCreateInfo.adoc[]

An application must: set pname:type to ename:XR_TYPE_INSTANCE_CREATE_INFO.
"""
    src = SourceFile("clean.adoc", clean_adoc)
    assert run_checks([src], all_checks) is False


def test_find_default_sources():
    sources = find_default_sources()
    assert len(sources) > 0
    assert any(s.suffix == ".adoc" for s in sources)
    assert any(s.suffix == ".xml" for s in sources)


def test_failure_summary_output(capsys, all_checks):
    src1 = SourceFile("doc1.adoc", "slink:xrFoo\n")
    src2 = SourceFile("doc2.adoc", "openXr\n")
    failed = run_checks([src1, src2], all_checks)
    assert failed is True
    captured = capsys.readouterr().out
    assert "Failures detected: 2 errors found across 2 files." in captured


def test_load_sources(tmp_path):
    f1 = tmp_path / "test.adoc"
    f1.write_text("Hello world", encoding="utf-8")
    loaded = load_sources([f1], tmp_path)
    assert len(loaded) == 1
    assert loaded[0].display_path == "test.adoc"
    assert loaded[0].text == "Hello world"
