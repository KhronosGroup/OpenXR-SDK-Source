#!/usr/bin/env python3
#
# Copyright (c) 2018-2026 The Khronos Group Inc.
#
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
check_markup.py - Search for easily correctable markup and style guide errors
in OpenXR AsciiDoctor specification sources and XML fragments.

Usage:
    scripts/check_markup.py [-Werror] [files...]
"""

import argparse
import re
import sys
from pathlib import Path
from typing import List, NamedTuple, Sequence
from findBareNormatives import load_allowlist

SCRIPT_DIR = Path(__file__).resolve().parent
SPEC_DIR = SCRIPT_DIR.parent
ROOT = SPEC_DIR.parent

ALLOWLIST_PATH = SCRIPT_DIR / "bare_normatives_allowlist.txt"


class Check(NamedTuple):
    pattern: str
    description: str
    use_allowlist: bool = False


class SourceFile(NamedTuple):
    display_path: str
    text: str


class AllowlistEntry(NamedTuple):
    display_path: str
    text: str


def check_link_markup(letter: str, category: str, expected: str, partial_regex: str) -> Check:
    desc = (
        f"'{letter}link:' is for linking to OpenXR {category}, which should {expected}. "
        f"Name might be misspelled or '{letter}link:' might be the wrong markup macro to use."
    )
    return Check(rf"{letter}link:{partial_regex}", desc)


def check_name_markup(letter: str, category: str, expected: str, partial_regex: str) -> Check:
    desc = (
        f"'{letter}name:' is for {category} with no anchor to link to in the spec, "
        f"and OpenXR {category} should {expected}. "
        f"Name might be misspelled or '{letter}name:' might be the wrong markup macro to use."
    )
    return Check(rf"{letter}name:{partial_regex}", desc)


def check_text_markup(letter: str, category: str, expected: str, partial_regex: str) -> Check:
    desc = (
        f"'{letter}text:' is for formatting text like {category}, and OpenXR {category} should {expected}. "
        f"Name might be misspelled or '{letter}text:' might be the wrong markup macro to use."
    )
    return Check(rf"{letter}text:{partial_regex}", desc)


def check_markups(
    letter: str,
    category: str,
    expected: str,
    pattern: str,
    markup_types: Sequence[str],
) -> List[Check]:
    checks: List[Check] = []
    for markup_type in markup_types:
        if markup_type == "link":
            checks.append(check_link_markup(letter, category, expected, pattern))
        elif markup_type == "name":
            checks.append(check_name_markup(letter, category, expected, pattern))
        elif markup_type == "text":
            checks.append(check_text_markup(letter, category, expected, pattern))
    return checks


def get_all_checks() -> List[Check]:
    checks: List[Check] = []

    # "f" markup: check function naming convention
    checks.extend(check_markups("f", "function names", "start with xr", r"X[rR]", ["link", "name", "text"]))

    # "s" markup: check structure naming convention
    checks.extend(check_markups("s", "structure type names", "start with Xr", r"xr", ["link", "name", "text"]))

    # "e" markup: enumerated types (elink) and enumerant names (ename, etext)
    checks.append(check_link_markup("e", "enumerated type names", "start with Xr followed by a capital letter", r"x[Rr]"))
    checks.append(check_link_markup("e", "enumerated type names", "start with Xr followed by a capital letter", r"Xr[^A-Z]"))
    checks.extend(check_markups("e", "enumerant names", "start with XR_ followed by another capital letter", r"(x[rR]|Xr|XR[^_]|XR_[^A-Z])", ["name", "text"]))

    # "p" markup: check parameter and member naming convention
    checks.extend(check_markups("p", "parameter and member names", "typically not start with the letters 'xr'", r"[xX][rR]", ["name", "text"]))
    checks.append(Check(r"plink:", "'plink:' is not a valid markup macro. Perhaps 'pname:' was meant?"))

    # "d" markup: check define naming convention
    checks.extend(check_markups("d", "C definition names", "start with XR_ followed by another capital letter",
                  r"(x[rR]|Xr|XR[^_A]|XR_[^A-Z])", ["link", "name"]))

    # XR_ERROR_anything marked up with something other than "e" markup
    checks.append(Check(
        r"(.link|[^e]name|[^e]text|code):XR_ERROR_",
        "All XR_ERROR_... identifiers should be marked up with 'ename:', or rarely 'etext:' (for identifiers with wildcards/placeholders)",
    ))

    # Things missed in conversion/cleanup - trailing backtick.
    checks.append(Check(
        r"(.link|.name|.text|code|basetype):[a-zA-Z0-9_]+`",
        "Extraneous backtick at the end of a markup macro",
    ))

    # One instead of two colons for scope.
    checks.append(Check(
        r"\b(?:slink|flink):[a-zA-Z0-9_]+:pname:",
        "Missing colon in slink:something::pname:membername or similar",
    ))

    # Member reference is missing pname:.
    checks.append(Check(
        r"\b(?:slink|flink):[a-zA-Z0-9_]+::(?!pname:)[a-zA-Z0-9_]+",
        "Missing pname: in slink:something::pname:membername or similar",
    ))

    # Bad spelling.
    checks.append(Check(r"[Oo]penXr", "This should be spelled OpenXR"))

    checks.append(Check("’", "Please replace with a non-smart quote"))

    # AsciiDoctor markup errors
    checks.append(Check(
        r"^(ifdef|ifndef|endif|include)::(?!.*\]\r?$).*",
        "ifdef/ifndef/endif/include lines must end in []",
    ))

    checks.append(Check(
        r"(.link|.name|.text|code|basetype)::",
        "Should only have a single colon following the name of a markup macro",
    ))

    checks.append(Check(r"\bbasetpe:", "Probable misspelling of basetype:"))

    # Style guide section 5.1.6
    checks.append(Check(r"\b[Cc]ompile-time", "Per the style guide, 'compile time' is two words"))
    checks.append(Check(r"\b[Cc]olorspace", "Per the style guide, 'color space' is two words"))
    checks.append(Check(r"\b[dD]ouble( ?)buffer", "Per the style guide, 'double-buffer' is hyphenated"))
    checks.append(Check(r"\b[Ee]ntry(-?)point", "Per the style guide, 'entry point' is two words"))
    checks.append(Check(r"(?<!/)\b(Github|git[hH]ub)\b", "Per the style guide, 'GitHub' is the proper captalization"))
    checks.append(Check(r"\b[mM]ip[- ]map", "Per the style guide, 'mipmap' is one word"))
    checks.append(Check(r"\b[sS]wap[- ]chain", "Per the style guide, 'swapchain' is one word"))
    checks.append(Check(r"\b[Pp]re-", "Per the style guide, do not include a hyphen when using the prefix 'pre' to indicate 'prior to'"))
    checks.append(Check(r"\b[Cc]ompositor\s+[Ll]ayer", "We have decided to consistently use 'composition layer' rather than 'compositor layer'"))
    checks.append(Check(r"\b[Mm]ulti(-?)[Pp]rojection", "We have decided to consistently use 'projection' rather than 'multiprojection'"))
    checks.append(Check(r"\b[Bb]ehaviour", "Per the style guide, use American spelling: behavior"))

    checks.append(Check(r"`NULL`", "Per the style guide, the text NULL should be marked up as code:NULL"))

    checks.append(Check(r"\b[tT]he\s+[tT]he\b", "Typo: the the"))
    checks.append(Check(r"\b[aA]nd\s+[aA]nd\b", "Typo: and and"))

    checks.append(Check(r"[tT][oO][dD][oO](?!.*\(i/[0-9]+)", "No TODO without associated issue notated as TODO(i/issuenum)"))

    checks.append(Check(r"\b[0-9]d\b", "We use 2D, 3D, 4D etc... over 2d, 3d, 4d"))

    checks.append(Check(r"\b[Ee][.]g[.],", "Remove comma after e.g."))
    checks.append(Check(r"\b[Ii][.]e[.],", "Remove comma after i.e."))

    checks.append(Check(r"\b[Ii]e\b", "Spell it i.e."))
    checks.append(Check(r"\b[Ee]g\b", "Spell it e.g."))

    checks.append(Check(r"\bThe\s+function\s+flink:\w*", "Put the word 'function' after the identifier"))
    checks.append(Check(r"\bThe\s+structure\s+slink:\w*", "Put the word 'structure' after the identifier"))
    checks.append(Check(r"\bslink:[a-zA-Z0-9]+\s+struct\b", "Put the full word 'structure' after the identifier"))
    checks.append(Check(r"\bThe\s+slink:[a-zA-Z0-9]+\s+is\s+defined\s+as\b", "Put the word 'structure' after the identifier"))
    checks.append(Check(r"\bThe\s+flink:[a-zA-Z0-9]+\s+is\s+defined\s+as\b", "Put the word 'function' after the identifier"))

    checks.append(Check(r":(may|must|can|cannot|should)\b", "Colon goes after the normative word, not before"))
    checks.append(Check(r"\bmay:\s+not\b", "'may: not' is invalid normative language. Use 'must: not' instead", use_allowlist=True))

    checks.append(Check(r"\bstructure\s+is\s+defined\s+as\s+follows\b", "Remove the word 'follows'"))
    checks.append(Check(r"\bfunction\s+is\s+defined\s+as\s+follows\b", "Remove the word 'follows'"))

    checks.append(Check(r"\ban\s+extension-specific\s+structure\b", "This stock description is outdated, see other structures and/or style guide"))
    checks.append(Check(r"\bpname:type\s+is\s+the\s+type\s+of\s+this\s+struct\b",
                  "This stock description is outdated, see other structures and/or style guide"))

    checks.append(Check(r"\ba\s+[sfe]link:\w+", "This should be 'an' instead of 'a'"))
    checks.append(Check(r"\ba\s+basetype:X\w*", "This should be 'an' instead of 'a'"))

    checks.append(Check(
        r"include::\.\./(meta/|\.\./\.\./\.\./generated/)",
        "All generated files have moved and should now be referenced with attribute references like {generated}",
    ))
    checks.append(Check(r"include::\{INCS-VAR\}", "Replace {INCS-VAR} with {generated}"))

    checks.append(Check(
        r"\b([Dd]on't|[Cc]an't|[Ww]on't|[Ss]houldn't|[Dd]oesn't|[Aa]ren't|[Hh]aven't|[Hh]asn't|[Dd]idn't|[Ii]sn't|[Yy]ou're|[Ww]e're|[Ii]t's|[Tt]hat's|[Tt]here's)\b",
        "Do not use contractions",
    ))

    return checks


def find_default_sources(spec_dir: Path = SPEC_DIR) -> List[Path]:
    sources: List[Path] = []

    # sources/chapters/*.adoc
    chapters_dir = spec_dir / "sources" / "chapters"
    if chapters_dir.is_dir():
        sources.extend(sorted(chapters_dir.rglob("*.adoc")))

    # registry/xr.fragmented.xml
    frag = spec_dir / "registry" / "xr.fragmented.xml"
    if frag.is_file():
        sources.append(frag)

    # registry/fragments/[!.]*.xml
    frag_dir = spec_dir / "registry" / "fragments"
    if frag_dir.is_dir():
        sources.extend(sorted(p for p in frag_dir.rglob("[!.]*.xml") if p.is_file()))

    return sources


def load_sources(paths: Sequence[Path], spec_dir: Path = SPEC_DIR) -> List[SourceFile]:
    loaded: List[SourceFile] = []
    resolved_spec_dir = spec_dir.resolve()
    for path in paths:
        try:
            display = str(path.resolve().relative_to(resolved_spec_dir)).replace("\\", "/")
        except ValueError:
            display = str(path).replace("\\", "/")

        try:
            text = path.read_text(encoding="utf-8")
            loaded.append(SourceFile(display, text))
        except FileNotFoundError:
            print(f"Warning: file not found: {path}", file=sys.stderr)
    return loaded


class Match(NamedTuple):
    check: Check
    display_path: str
    line_no: int
    source_line: str
    snippet: str


def find_matches(sources: Sequence[SourceFile], checks: Sequence[Check]) -> List[Match]:
    matches: List[Match] = []
    for check in checks:
        pattern = re.compile(check.pattern, re.MULTILINE)
        for src in sources:
            text = src.text
            for m in pattern.finditer(text):
                line_no = text.count("\n", 0, m.start()) + 1
                matched_text = m.group(0)

                line_start = text.rfind("\n", 0, m.start()) + 1
                line_end = text.find("\n", m.start())
                if line_end == -1:
                    line_end = len(text)
                source_line = text[line_start:line_end].rstrip()

                if "\n" in matched_text:
                    # Multiline match: collapse whitespace
                    snippet = re.sub(r"\s+", " ", matched_text)
                else:
                    snippet = source_line

                matches.append(Match(check, src.display_path, line_no, source_line, snippet))
    return matches


def is_allowlisted(match: Match, allowlist: set[AllowlistEntry]) -> bool:
    if not match.check.use_allowlist:
        return False

    return AllowlistEntry(match.display_path, match.snippet) in allowlist


def run_checks(sources: Sequence[SourceFile], checks: Sequence[Check], allowlist: dict = None) -> bool:
    all_matches = find_matches(sources, checks)
    if not all_matches:
        return False

    matches = [m for m in all_matches if not (
        m.check.use_allowlist
        and allowlist
        and m.source_line in allowlist.get(Path(m.display_path).name, set())
    )]

    if not matches:
        return False

    matches_by_check: dict[Check, List[Match]] = {}
    for m in matches:
        matches_by_check.setdefault(m.check, []).append(m)

    for check, check_matches in matches_by_check.items():
        for m in check_matches:
            print(f"{m.display_path}:{m.line_no}:{m.snippet}")
        print("")
        print(f"*** Error: Above lines matched grep with \"{check.pattern}\"")
        print(f"*** {check.description}")
        print("")
        print("")

    num_errors = len(matches)
    files = {m.display_path for m in matches}
    num_files = len(files)
    file_word = "file" if num_files == 1 else "files"
    error_word = "error" if num_errors == 1 else "errors"
    print(f"Failures detected: {num_errors} {error_word} found across {num_files} {file_word}.")

    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Check AsciiDoctor markup and XML fragments for common errors.")
    parser.add_argument(
        "-Werror",
        action="store_true",
        help="Treat warnings/markup issues as errors (retained for Makefile compatibility)",
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Optional files to check. If omitted, all default spec chapters and XML fragments are checked.",
    )
    args = parser.parse_args()

    if args.files:
        paths = [Path(f).resolve() for f in args.files]
    else:
        paths = find_default_sources()

    sources = load_sources(paths)
    checks = get_all_checks()

    allowlist = load_allowlist(str(ALLOWLIST_PATH))
    failed = run_checks(sources, checks, allowlist)

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
