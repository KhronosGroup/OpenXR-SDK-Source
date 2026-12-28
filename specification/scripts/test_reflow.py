#!/usr/bin/env python3
#
# Copyright 2023-2026 The Khronos Group Inc.
#
# SPDX-License-Identifier: Apache-2.0
#
# Author(s):    Shahbaz Youssefi <syoussefi@google.com>
#
# Purpose:      This file contains tests for reflow.py

import pytest

from collections import namedtuple
import os

from reflib import loadFile
from reflow import reflowAllAdocFiles, reflowFile

testsDir = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'reflow-tests')
resultsDir = os.path.join(testsDir, 'results')

Variations = namedtuple('Variations', ['reflow', 'addVUID'])

def makeTestId(variations):
    separator = ''
    testid = ''

    if not variations.reflow:
        testid += f"{separator}noreflow"
        separator = '-'

    if not variations.addVUID:
        testid += f"{separator}novuid"
        separator = '-'

    if testid == '':
        testid = 'default'

    return testid

class ReflowArgs:
    def __init__(self, variations):
        self.overwrite = False
        self.nowrite = False
        self.outDir = os.path.join(resultsDir, makeTestId(variations))
        self.check = True
        self.checkVUID = True
        self.noflow = not variations.reflow
        self.margin = 76
        self.suffix = ''
        self.nextvu = 10000 if variations.addVUID else None
        self.maxvu = 99999
        self.warnCount = 0
        self.vuidDict = {}

        self.variations = variations

variations = [
    Variations(False, False),
    Variations(False, True),
    Variations(True, False),
    Variations(True, True),
]

@pytest.fixture(params=variations, ids=makeTestId)
def args(request):
    return ReflowArgs(request.param)

def getPath(*names):
    return os.path.join(testsDir, *names)

def match_with_expected(resultFile, expectation):
    result, result_newline = loadFile(resultFile)
    expect, expect_newline = loadFile(expectation)

    assert(result_newline == expect_newline)
    assert(result == expect)

def run_reflow_test(args, filetag):
    testid = makeTestId(args.variations)

    source = f"src-{filetag}.adoc"
    expect = f"expect-{filetag}-{testid}.adoc"

    filename = getPath(source)

    reflowFile(filename, args)

    match_with_expected(getPath(resultsDir, testid, source), getPath(expect))

def match_warn_count(args, expected):
    assert(args.warnCount == expected)

def match_vuid_dict(args, expectedExisting, expectedNew):
    expected = expectedExisting
    if args.nextvu is not None:
        expected = expected | expectedNew

    assert(sorted(args.vuidDict.keys()) == sorted(expected.keys()))

    for vuid, locations in args.vuidDict.items():
        for location, expectedLocation in zip(locations, expected[vuid]):
            filename, tagline = location
            expectedFilename, expectedTag = expectedLocation

        assert(expectedFilename in filename)
        assert(expectedTag in tagline)

def test_text(args):
    """Basic test of text reflow."""
    run_reflow_test(args, 'text')
    match_warn_count(args, 0)
    match_vuid_dict(args, {}, {})

def test_table(args):
    """Basic test that ensures tables are not reformatted."""
    run_reflow_test(args, 'table')
    match_warn_count(args, 0)
    match_vuid_dict(args, {}, {})

def test_reflow_all_adoc_files_skips_no_reflow_dirs(tmp_path, monkeypatch):
    """Test that reflowAllAdocFiles skips spec_no_reflow_dirs and visits each file once."""
    import reflow

    (tmp_path / "chapters" / "nested").mkdir(parents=True)
    (tmp_path / "scripts" / "reflow-tests").mkdir(parents=True)

    root_file = tmp_path / "root.adoc"
    chapter_file = tmp_path / "chapters" / "chapter.adoc"
    nested_file = tmp_path / "chapters" / "nested" / "ext.adoc"
    skipped_file = tmp_path / "scripts" / "skipped.adoc"
    skipped_nested_file = tmp_path / "scripts" / "reflow-tests" / "src-text.adoc"

    for f in (root_file, chapter_file, nested_file, skipped_file, skipped_nested_file):
        f.write_text("= Title\n", encoding="utf-8")

    visited = []
    monkeypatch.setattr(reflow, "reflowFile", lambda filename, _args: visited.append(os.path.normpath(filename)))

    reflowAllAdocFiles(str(tmp_path), ReflowArgs(Variations(True, False)))

    expected = [
        os.path.normpath(str(root_file)),
        os.path.normpath(str(chapter_file)),
        os.path.normpath(str(nested_file)),
    ]
    assert visited == expected

