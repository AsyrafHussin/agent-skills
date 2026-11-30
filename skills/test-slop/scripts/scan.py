#!/usr/bin/env python3
"""
test-slop scanner: lists CANDIDATES for review in a PHP (Pest / PHPUnit) or TS (Vitest / Jest) test suite.

It never decides. Every flag is a lead for a human or agent to read, and nothing is deleted on a flag alone
(see rules/gate-evidence-ladder.md). Standard library only, read-only.

    python3 scan.py [project_root] [--tests tests] [--json out.json] [--top 15]

Flags per test:
  no-assertion     body has no assertion, expectation, expected exception or mock expectation
                   (assertTrue(true), expect(true)->toBeTrue() and addToAssertionCount(1) do not count)
  status-only      HTTP test whose only checks are 2xx statuses (assertOk / assertStatus(200) / ...);
                   403 / 404 / redirect checks are access tests and are not flagged
  type-only        only instanceof / toBeArray / not->toBeNull style checks
  reads-source     reads app / resources / lang source files as text (file_get_contents, File::get, readFileSync)
  long             body over --long lines (default 60)
  sleeps           sleep / usleep / setTimeout-await in the body
  skipped          ->skip() / ->todo() / markTestSkipped / it.skip / it.todo
  exact-copy       asserts a sentence (25+ characters) that is also a value in the lang / locale files:
                   the copy is pinned instead of the key, so every wording change breaks the test
Per suite:
  same-shape       groups of tests whose bodies are identical once strings and numbers are blanked
Per file:
  giant-file       over 1000 lines
  comment-heavy    over 25% comment lines

Tests matching a line of .test-slop/protected.txt (a path or test-name fragment) are marked [protected]:
they may be merged or strengthened, never deleted (rules/keep-protected-contracts.md).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

PHP_START = re.compile(
    r"""(?:^|[\s;(])(?:it|test)\(\s*(['"])(?P<pest>.+?)(?<!\\)\1\s*,\s*(?:static\s+)?(?:function|fn)\b"""
    r"""|function\s+(?P<unit>test\w*)\s*\("""
    r"""|#\[Test\][\s\S]{0,200}?function\s+(?P<attr>\w+)\s*\("""
    r"""|(?:^|[\s;(])(?:it|test)\(\s*(?P<tq>['"])(?P<todo>.+?)(?<!\\)(?P=tq)\s*\)\s*->\s*todo\(""",   # it('x')->todo()
)
TS_START = re.compile(
    r"""(?:^|[\s;(])(?:(?:it|test)(?:\.(?:only|concurrent|skip|todo|fails|fixme))?|xit|xtest)\(\s*([`'"])(?P<ts>.+?)(?<!\\)\1\s*[,)]"""
)

EXPECTATION = r"->(?:not->)?to(?:Be|Equal|Have|Contain|Match|Throw|Start|End|Return)\w*\("
ASSERT = re.compile(
    r"\b(?:assert|expect|verify)\w*\s*\(|->assert\w+\(|" + EXPECTATION + r"|expectException\w*\(|->throws(?:If|Unless)?\("
    r"|toThrow|waitForURL\(|doesntExpect\w*\(|shouldReceive|shouldHaveReceived|shouldNotHaveReceived|shouldNotReceive|->once\(\)|->twice\(\)|->times\(|\bfail\(|"
    r"Assert::|\.toBe|\.toEqual|\.toMatch|\.toHave|\.toContain|\.resolves|\.rejects|assertDatabase|Bus::assert|"
    r"Queue::assert|Event::assert|Mail::assert|Notification::assert|Http::assert|Storage::\w+\(\)->assert"
)
STATUS_OK = re.compile(r"assert(?:Ok|Successful|Created|NoContent)|assertStatus\(\s*20\d\s*\)")
ASSERT_TOKEN = re.compile(
    r"assert\w+(?:\(\s*\d+\s*\))?|expectsOutput\w*|doesntExpectOutput\w*|expectsQuestion|expectsTable|" + EXPECTATION[:-2]
    + r"|\bexpect\(|shouldReceive|shouldHaveReceived|shouldNotHaveReceived|->throws"
)
TYPE_ONLY = re.compile(r"assertInstanceOf|toBeInstanceOf|assertIs(?:Array|String|Int|Bool)|toBe(?:Array|String|Int|Bool|Object|Truthy|Falsy)\b|not->toBeNull|assertNotNull|toBeDefined")
SOURCE = re.compile(
    r"(?:file_get_contents|File::get|readFileSync|readFile)\s*\(\s*(?:base_path|app_path|resource_path|lang_path|database_path|__DIR__|path\.(?:join|resolve))"
)
SLEEP = re.compile(r"\b(?:u?sleep\s*\(|Sleep::for|setTimeout\s*\(|new Promise\(\s*r\w*\s*=>\s*setTimeout)")
SKIP = re.compile(r"->skip\(|->todo\(|markTestSkipped|markTestIncomplete|\b(?:it|test)\.(?:skip|todo|fixme)\(|\bx(?:it|test)\(|test\.skip\(\)")
EXACT = re.compile(
    r"""(?:assertSee\w*|assertDontSee\w*|toContain|assertStringContainsString|toBe|assertSame|assertEquals|toHaveText|toContainText|getByText"""
    r"""|assertSessionHas|assertJsonPath|assertJsonFragment)"""
    r"""\s*\((?:\s*['"][\w.*-]+['"]\s*,)?\s*(['"`])([^'"`]{25,})\1"""
)
# getBy* / findBy* throw when the element is missing, so expect(getByText(..)).toBeTruthy() is a real presence check
RICH = re.compile(r"assertInertia|assertJson|assertExactJson|assertDatabase|::assert|assertSee|toMatchArray|toEqual|toBe\(|assertSame|assertEquals|\b(?:get|find)(?:All)?By[A-Z]\w*\(")
TRIVIAL = re.compile(
    r"\$this->assertTrue\(\s*true\s*\)\s*;|\bexpect\(\s*true\s*\)->toBeTrue\(\)\s*;?|\$this->assertSame\(\s*1\s*,\s*1\s*\)\s*;"
    r"|\bexpect\(\s*true\s*\)\.toBe\(\s*true\s*\)\s*;?|\$this->addToAssertionCount\(\s*1\s*\)\s*;"
)
SKIP_DIRS = {"node_modules", "vendor", "__snapshots__", "fixtures", "Fixtures", ".git"}
COMMENT = re.compile(r"^\s*(?://|\*|/\*|#(?!\[))")


def matching(text: str, i: int, php: bool) -> int:
    """Index of the bracket closing the one at text[i] ('(' or '{'), skipping strings and comments; len(text) if none."""
    open_c = text[i]
    close_c = ")" if open_c == "(" else "}"
    depth, j, n = 0, i, len(text)
    while j < n:
        c = text[j]
        if c in "'\"`":
            q, j = c, j + 1
            while j < n and text[j] != q:
                j += 2 if text[j] == "\\" else 1
        elif text.startswith("//", j) or (php and c == "#" and not text.startswith("#[", j)):
            j = text.find("\n", j)
            j = n if j < 0 else j
        elif text.startswith("/*", j):
            j = text.find("*/", j + 2)
            j = n if j < 0 else j + 1
        elif c == open_c:
            depth += 1
        elif c == close_c:
            depth -= 1
            if depth == 0:
                return j
        j += 1
    return n


def strip_comments(code: str, php: bool) -> str:
    """The code without // # /* */ comments, leaving strings (and the // in their URLs) alone."""
    out, j, n = [], 0, len(code)
    while j < n:
        c = code[j]
        if c in "'\"`":
            k = j + 1
            while k < n and code[k] != c:
                k += 2 if code[k] == "\\" else 1
            out.append(code[j : k + 1]); j = k + 1
        elif code.startswith("//", j) or (php and c == "#" and not code.startswith("#[", j)):
            k = code.find("\n", j); j = n if k < 0 else k
        elif code.startswith("/*", j):
            k = code.find("*/", j + 2); j = n if k < 0 else k + 2
        else:
            out.append(c); j += 1
    return "".join(out)


def body_from(text: str, start: int, php: bool = True) -> tuple[str, int]:
    """The body of the first '{' after `start`, and the index of its closing '}'."""
    i = text.find("{", start)
    if i < 0:
        return "", start
    j = matching(text, i, php)
    return text[i + 1 : j], j


PHP_CALLBACK = re.compile(
    r"(?:static\s+)?function\s*\([^)]*\)\s*(?:use\s*\([^)]*\)\s*)?(?::\s*[\w\\?|]+\s*)?\{"
    r"|(?P<arrow>(?:static\s+)?fn\s*\([^)]*\)\s*(?::\s*[\w\\?|]+\s*)?=>)"
)
TS_CALLBACK = re.compile(r"=>\s*\{|function\s*\w*\s*\([^)]*\)\s*\{|(?P<arrow>=>)")
CHAIN_STEP = re.compile(r"\s*->\s*\w+\s*\(")


def callback_body(text: str, open_paren: int, php: bool) -> tuple[str, int]:
    """The test callback's body inside it(...)/test(...), and the index of the call's closing ')'.

    Handles closures and functions with braces, and arrow functions without them (Pest `fn () => …`,
    JS `() => expect(…)`), whose body is the expression up to the end of the call."""
    close = matching(text, open_paren, php)
    inside_end = close
    m = (PHP_CALLBACK if php else TS_CALLBACK).search(text, open_paren, inside_end)
    if not m:
        return "", close
    if m.group("arrow"):
        return text[m.end() : inside_end], close
    brace = m.end() - 1
    return text[brace + 1 : matching(text, brace, php)], close


def shape(body: str, php: bool = True) -> str:
    b = strip_comments(body, php)
    b = re.sub(r"'(?:\\.|[^'])*'|\"(?:\\.|[^\"])*\"|`(?:\\.|[^`])*`", "S", b)
    b = re.sub(r"\b\d+(?:\.\d+)?\b", "N", b)
    return hashlib.md5(re.sub(r"\s+", "", b).encode()).hexdigest()


def scan(root: str, tests_dirs: list[str], long_lines: int) -> dict:
    tests, files = [], []
    def walked():
        seen = set()
        for d in tests_dirs:
            for dp, dirs, fs in os.walk(os.path.join(root, d)):
                dirs[:] = [x for x in dirs if x not in SKIP_DIRS]   # pruned while walking
                real = os.path.realpath(dp)
                if real in seen:
                    dirs[:] = []
                    continue
                seen.add(real)
                yield dp, dirs, fs
    for dp, dirs, fs in walked():
        dirs[:] = [d for d in dirs if d not in ("node_modules", "vendor", "__snapshots__", "fixtures", "Fixtures")]
        for f in fs:
            is_php = f.endswith("Test.php")
            is_ts = re.search(r"\.(?:test|spec)\.[cm]?[jt]sx?$", f) is not None
            if not (is_php or is_ts):
                continue
            path = os.path.join(dp, f)
            rel = os.path.relpath(path, root)
            text = open(path, encoding="utf-8", errors="ignore").read()
            lines = text.split("\n")
            ccount = sum(1 for l in lines if COMMENT.match(l))
            files.append({"file": rel, "lines": len(lines), "comment_ratio": round(ccount / max(len(lines), 1), 2)})
            pattern = TS_START if is_ts else PHP_START
            pos = 0
            while True:
                m = pattern.search(text, pos)
                if not m:
                    break
                name = m.group("ts") if is_ts else (m.group("pest") or m.group("unit") or m.group("attr") or m.group("todo"))
                chained = ""
                if not is_ts and m.group("todo"):
                    body, end, chained = "", m.end(), "->todo()"
                elif is_ts or m.group("pest"):
                    # it('name', <callback>): find the call's own '(' (just before the name's quote)
                    open_paren = text.rfind("(", m.start(), m.start(1))
                    body, end = callback_body(text, open_paren, php=not is_ts)
                    # Pest chains after the call: ->with([...])->skip(...)->throws(...)
                    k = end + 1
                    while True:
                        step = CHAIN_STEP.match(text, k)
                        if not step:
                            break
                        close = matching(text, step.end() - 1, True)
                        chained += text[k : close + 1]
                        k = close + 1
                else:
                    body, end = body_from(text, m.end())
                name_group = "ts" if is_ts else next(g for g in ("pest", "unit", "attr", "todo") if m.group(g))
                line = text.count("\n", 0, m.start(name_group)) + 1
                tests.append({"file": rel, "line": line, "name": name, "body": body, "chain": chained,
                              "decl": m.group(0), "php": not is_ts})
                pos = max(end, m.end())
    return {"tests": tests, "files": files, "long": long_lines, "copy": copy_values(root), "protected": protected_patterns(root)}


def protected_patterns(root: str) -> list[str]:
    """Lines of .test-slop/protected.txt: a path fragment or test-name fragment per line, # for comments."""
    path = os.path.join(root, ".test-slop", "protected.txt")
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [l.strip() for l in fh if l.strip() and not l.lstrip().startswith("#")]


def copy_values(root: str) -> list[str]:
    """Every string in the app's JSON translation files (lang/*.json, locales/**/*.json)."""
    values: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, str):
            values.append(node)
        elif isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    php_value = re.compile(r"""=>\s*(['"])((?:\\.|(?!\1).)*)\1""", re.S)
    for d in ("lang", "resources/lang", "resources/js/locales", "src/locales", "locales", "public/locales"):
        for dp, _, fs in os.walk(os.path.join(root, d)):
            for f in fs:
                path = os.path.join(dp, f)
                try:
                    with open(path, encoding="utf-8") as fh:
                        if f.endswith(".json"):
                            walk(json.load(fh))
                        elif f.endswith(".php"):   # lang/en/messages.php: return ['key' => 'Text', ...]
                            values.extend(v for _, v in php_value.findall(fh.read()))
                except (ValueError, OSError):
                    pass
    return values


def classify(data: dict) -> dict:
    flags = defaultdict(list)
    groups = defaultdict(list)
    for t in data["tests"]:
        b = t["body"]
        # Assertions are looked for in code only: a comment saying "assert later" is not an assertion.
        both = TRIVIAL.sub("", strip_comments(b + t["chain"], t["php"]))   # assertTrue(true) and friends check nothing
        both_decl = t["decl"] + both
        asserts = ASSERT.findall(both)
        ref = {"file": t["file"], "line": t["line"], "name": t["name"][:120]}
        if any(p.lower() in t["file"].lower() or p.lower() in t["name"].lower() for p in data["protected"]):
            ref["protected"] = True   # rules/keep-protected-contracts.md: MERGE or STRENGTHEN only
        if SKIP.search(both_decl):
            flags["skipped"].append(ref)
        if not asserts and not SKIP.search(both_decl):
            flags["no-assertion"].append(ref)
        elif asserts:
            tokens = ASSERT_TOKEN.findall(both)
            if tokens and all(STATUS_OK.fullmatch(x) for x in tokens):
                flags["status-only"].append(ref)
            elif TYPE_ONLY.search(both) and len(asserts) <= 2 and not RICH.search(both):
                flags["type-only"].append(ref)
        if SOURCE.search(b):
            flags["reads-source"].append(ref)
        if b.count("\n") > data["long"]:
            flags["long"].append({**ref, "lines": b.count("\n")})
        if SLEEP.search(b):
            flags["sleeps"].append(ref)
        for _, s in EXACT.findall(b):
            if " " in s and any(s in v for v in data["copy"]):
                flags["exact-copy"].append({**ref, "text": s[:80]})
                break
        if b.strip():
            groups[shape(b, t["php"])].append(ref)
    same = sorted((g for g in groups.values() if len(g) > 1), key=len, reverse=True)
    files = data["files"]
    return {
        "tests": len(data["tests"]),
        "files": len(files),
        "flags": dict(flags),
        "same_shape": same,
        "giant_files": sorted((f for f in files if f["lines"] > 1000), key=lambda f: -f["lines"]),
        "comment_heavy": sorted((f for f in files if f["comment_ratio"] > 0.25 and f["lines"] > 40), key=lambda f: -f["comment_ratio"]),
    }


def report(r: dict, top: int) -> str:
    out = [f"# test-slop scan: {r['tests']} tests in {r['files']} files", "", "Candidates only. Read each one before acting (rules/gate-evidence-ladder.md).", ""]
    same_n = sum(len(g) for g in r["same_shape"])
    out += ["| Flag | Count |", "|---|---|"]
    out.append(f"| same-shape (in {len(r['same_shape'])} groups) | {same_n} |")
    for k in ("status-only", "no-assertion", "type-only", "reads-source", "exact-copy", "long", "sleeps", "skipped"):
        out.append(f"| {k} | {len(r['flags'].get(k, []))} |")
    out.append(f"| giant-file (>1000 lines) | {len(r['giant_files'])} |")
    out.append(f"| comment-heavy (>25%) | {len(r['comment_heavy'])} |")
    out.append("")
    if r["same_shape"]:
        out.append("## Largest same-shape groups (dataset candidates)")
        for g in r["same_shape"][:top]:
            out.append(f"- {len(g)} tests: " + "; ".join(
                f"{x['file']}:{x['line']} {x['name'][:50]}" + (" [protected]" if x.get("protected") else "") for x in g[:4]
            ) + (" ..." if len(g) > 4 else ""))
        out.append("")
    for k, v in r["flags"].items():
        out.append(f"## {k} ({len(v)})")
        for x in v[:top]:
            extra = f"  [{x['lines']} lines]" if "lines" in x else (f"  \"{x['text']}\"" if "text" in x else "")
            extra += "  [protected]" if x.get("protected") else ""
            out.append(f"- {x['file']}:{x['line']} {x['name'][:90]}{extra}")
        out.append("")
    if r["giant_files"]:
        out.append("## Giant files")
        out += [f"- {f['file']} ({f['lines']} lines)" for f in r["giant_files"][:top]]
        out.append("")
    if r["comment_heavy"]:
        out.append("## comment-heavy")
        out += [f"- {f['file']} ({round(f['comment_ratio'] * 100)}% comment lines)" for f in r["comment_heavy"][:top]]
        out.append("")
    return "\n".join(out)


def suite_dirs(root: str) -> list[str]:
    """The test folders: phpunit.xml's <testsuite><directory> entries, plus tests/ and resources/js if present."""
    dirs: list[str] = []
    for name in ("phpunit.xml", "phpunit.xml.dist", "phpunit.dist.xml"):
        path = os.path.join(root, name)
        if os.path.isfile(path):
            try:
                for suite in ET.parse(path).getroot().iter():
                    if suite.tag.endswith("testsuite"):
                        for el in suite:
                            if el.tag.endswith("directory") and el.text:
                                dirs.append(el.text.strip().lstrip("./") or ".")
            except ET.ParseError:
                pass
            break
    for d in ("tests", "resources/js", "src", "test", "__tests__"):
        if os.path.isdir(os.path.join(root, d)) and not any(d == x or d.startswith(x.rstrip("/") + "/") for x in dirs):
            if d in ("src", "test", "__tests__") and (dirs or os.path.isdir(os.path.join(root, "tests"))):
                continue
            dirs.append(d)
    return [d for d in dict.fromkeys(dirs) if os.path.isdir(os.path.join(root, d))]


def main() -> int:
    ap = argparse.ArgumentParser(description="List test-slop candidates (read-only).")
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--tests", action="append", default=None,
                    help="test folder relative to root; repeatable (default: tests and resources/js, else src / test / __tests__)")
    ap.add_argument("--json", help="also write the full result as JSON to this file")
    ap.add_argument("--top", type=int, default=15, help="examples shown per flag")
    ap.add_argument("--long", type=int, default=60, help="lines that make a test body long")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    tests_dirs = a.tests or suite_dirs(root) or ["."]
    result = classify(scan(root, tests_dirs, a.long))
    print(report(result, a.top))
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
