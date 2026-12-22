#!/usr/bin/env python3
"""Extract Claude Code's built-in spinner verbs from the installed binary.

The verb list lives baked inside the `claude` executable (native binary or
cli.js bundle) as a minified JS array. This regenerates /tmp/claude/spinner.txt
whenever a Claude Code update changes the list. The file is disposable: it is
recreated on demand and need not survive a reboot.

Resolution order for the binary (override with --binary):
  1. --binary PATH
  2. `claude` on $PATH, with symlinks resolved
  3. newest ~/.local/share/claude/versions/*
  4. common npm global @anthropic-ai/claude-code/cli.js locations

Extraction is version-resilient: it locates the array by the stable
`spinnerVerbs` resolver (`... .mode==="replace" ...`), not by the minified
variable name or the first/last verb.

From 2.1.341 the binary holds no JS source, only a precompiled JavaScriptCore
heap image; the verbs are then read from that image's string table (see
string_table_verbs).

Usage:
  extract-spinner-verbs.py                 # print single-line comma list to stdout
  extract-spinner-verbs.py -o FILE         # write single-line list to FILE
  extract-spinner-verbs.py --update        # overwrite /tmp/claude/spinner.txt
                                           #   (timestamped backup made first)
  extract-spinner-verbs.py --check [REF]   # diff vs REF (default spinner.txt);
                                           #   exit 1 if the list changed
Options:
  --binary PATH     explicit path to the claude executable / cli.js
  --lines           print one verb per line instead of a comma-separated line

Exit: 0 ok / unchanged, 1 --check found a difference, 2 error.
"""
import argparse
import glob
import os
import re
import shutil
import struct
import sys
from datetime import datetime

REF_DEFAULT = "/tmp/claude/spinner.txt"  # regenerable; need not survive a reboot

# A verb in the heap image's string table, as Latin-1 bytes: capitalized, ending
# in "ing" (or "in'"), hyphenated parts allowed. ANCHOR is a long-standing verb
# used to find the run of verbs in the table.
VERB_BYTES = re.compile(rb"[A-Z][a-z\xe0-\xff]+(?:-[a-z]+)*(?:ing|in')")
ANCHOR = b"Recombobulating"
ENTRY = 24  # bytes in one StringImpl entry


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


def resolve_binary(explicit):
    if explicit:
        if not os.path.isfile(explicit):
            die(f"--binary path not found: {explicit}")
        return explicit
    found = shutil.which("claude")
    if found:
        return os.path.realpath(found)
    versions = glob.glob(os.path.expanduser("~/.local/share/claude/versions/*"))
    versions = [v for v in versions if os.path.isfile(v)]
    if versions:
        def vkey(p):
            nums = re.findall(r"\d+", os.path.basename(p))
            return tuple(int(n) for n in nums)
        return max(versions, key=vkey)
    for cand in (
        "/opt/homebrew/lib/node_modules/@anthropic-ai/claude-code/cli.js",
        "/usr/local/lib/node_modules/@anthropic-ai/claude-code/cli.js",
        os.path.expanduser("~/.claude/local/node_modules/@anthropic-ai/claude-code/cli.js"),
    ):
        if os.path.isfile(cand):
            return cand
    die("could not locate a claude binary; pass one with --binary")


def decode_js_string(s):
    """Decode \\xNN and \\uNNNN escapes from a minified JS string literal."""
    s = re.sub(r"\\x([0-9A-Fa-f]{2})",
               lambda m: chr(int(m.group(1), 16)), s)
    s = re.sub(r"\\u([0-9A-Fa-f]{4})",
               lambda m: chr(int(m.group(1), 16)), s)
    return s


def parse_verbs(array_src):
    """Decode the string literals of a JS array body into candidate verbs.

    Keeps only short capitalized single tokens, which is what spinner verbs are.
    """
    raw = re.findall(r'"((?:[^"\\]|\\.)*)"', array_src)
    verbs = [decode_js_string(v) for v in raw]
    return [v for v in verbs if v and v[0].isupper() and " " not in v]


def die_out_of_date(path):
    die(f"no spinner verbs found in {path} — this extractor is out of date "
        "with this version of claude (the verb array's format has likely "
        "changed); extract-spinner-verbs.py likely needs to be updated")


def table_string(data, entry, delta):
    """Return the bytes of the StringImpl entry at file offset `entry`.

    `delta` is the entry's virtual address minus its file offset. Returns b""
    when the entry or its bytes lie outside the file.
    """
    if not 0 <= entry <= len(data) - 16:
        return b""
    _, length, addr = struct.unpack_from("<IIQ", data, entry)
    start = addr - delta
    return data[start:start + length] if start >= 0 else b""


def table_run(data, entry, delta, step):
    """Return the verbs of the entries past `entry`, walking by `step` bytes.

    A single non-verb is skipped; two in a row end the run.
    """
    run, misses = [], 0
    while misses < 2:
        entry += step
        s = table_string(data, entry, delta)
        if VERB_BYTES.fullmatch(s):
            run.append(s)
            misses = 0
        else:
            misses += 1
    return run


def string_table_verbs(data):
    """Read the verbs from a JavaScriptCore heap image (claude 2.1.341+).

    The image keeps every string once: a pool of bytes with no separators,
    indexed by a table of 24-byte StringImpl entries (u32 refcount 1, u32
    length, u64 virtual address of the bytes, u32 hash and flags, u32 0). The
    spinner verbs are one run of that table. Each entry with ANCHOR's length is
    tried as ANCHOR's entry, which fixes the address-to-offset delta; the
    longest run of verbs around a candidate wins.

    Blind spot: a verb whose string the code also uses earlier sits elsewhere
    in the table (2.1.341's "Processing"), and a verb not ending in "ing" does
    not match VERB_BYTES; neither is found.
    """
    anchors = [m.start() for m in re.finditer(re.escape(ANCHOR), data)]
    head = re.escape(struct.pack("<II", 1, len(ANCHOR)))
    entries = [m.start() for m in re.finditer(head, data)]
    best = []
    for at, entry in ((a, e) for a in anchors for e in entries):
        delta = struct.unpack_from("<Q", data, entry + 8)[0] - at
        run = (table_run(data, entry, delta, -ENTRY)[::-1] + [ANCHOR]
               + table_run(data, entry, delta, ENTRY))
        best = max(best, run, key=len)
    return [v.decode("latin-1") for v in best]


def extract_verbs(path):
    data = open(path, "rb").read()
    text = data.decode("latin-1")

    verbs = []

    # Primary: find the variable the spinnerVerbs resolver returns as its
    # default (`if(!r)return O;if(r.mode==="replace")...`), then take that
    # variable's array literal. The `.mode==="replace"` comparison is a stable
    # literal tied to spinnerVerbs semantics. Minified names are reused all
    # over the bundle, so the variable is assigned many times; take the first
    # assignment AFTER the resolver that holds verbs, else the nearest before.
    m = re.search(r'return\s*([\w$]+)\s*;\s*if\([^)]*\.mode\s*===\s*"replace"', text)
    if m:
        var = m.group(1)
        pat = re.compile(r"(?<![\w$])" + re.escape(var) + r"\s*=\s*\[([^\[\]]*)\]")
        found = [(a.start(), parse_verbs(a.group(1))) for a in pat.finditer(text)]
        found = [(pos, v) for pos, v in found if v]
        after = [v for pos, v in found if pos >= m.start()]
        before = [v for pos, v in found if pos < m.start()]
        if after:
            verbs = after[0]
        elif before:
            verbs = before[-1]

    # Fallback: the array literal (no nested brackets) that contains several
    # verbs almost certain to persist across versions.
    if not verbs:
        best = None
        for arr in re.finditer(r"\[([^\[\]]*)\]", text):
            body = arr.group(1)
            if all(f'"{w}"' in body for w in ("Thinking", "Working", "Pondering", "Creating")):
                if best is None or len(body) > len(best):
                    best = body
        if best is not None:
            verbs = parse_verbs(best)

    # 2.1.341+: no JS source, only a heap image
    if not verbs:
        verbs = string_table_verbs(data)

    if not verbs:
        die_out_of_date(path)

    # sanity: a real list has dozens of verbs
    if len(verbs) < 20:
        die(f"extracted only {len(verbs)} verbs — result looks wrong, aborting")
    return verbs


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--binary")
    ap.add_argument("-o", "--out")
    ap.add_argument("--update", action="store_true",
                    help=f"overwrite {REF_DEFAULT} (backup made first)")
    ap.add_argument("--check", nargs="?", const=REF_DEFAULT, metavar="REF",
                    help="diff against REF and exit 1 if changed")
    ap.add_argument("--lines", action="store_true")
    args = ap.parse_args()

    binary = resolve_binary(args.binary)
    verbs = extract_verbs(binary)
    print(f"extracted {len(verbs)} verbs from {binary}", file=sys.stderr)

    one_line = ",".join(verbs) + "\n"
    payload = "\n".join(verbs) + "\n" if args.lines else one_line

    if args.check is not None:
        ref = args.check
        try:
            old_raw = open(ref, encoding="utf-8").read()
        except OSError as e:
            die(f"cannot read reference {ref}: {e}")
        old = [w.strip() for w in old_raw.replace("\n", ",").split(",") if w.strip()]
        old_set, new_set = set(old), set(verbs)
        added = sorted(new_set - old_set)
        removed = sorted(old_set - new_set)
        if not added and not removed:
            print(f"✓ unchanged — {len(verbs)} verbs match {ref}")
            return 0
        print(f"✗ spinner verb list changed vs {ref}:")
        for v in added:
            print(f"    + {v}")
        for v in removed:
            print(f"    - {v}")
        print(f"\n  run with --update to refresh {REF_DEFAULT}")
        return 1

    target = REF_DEFAULT if args.update else args.out
    if target:
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
        if os.path.exists(target):
            ts = datetime.now().strftime("%y%m%d-%H%M%S")
            backup = f"{target}.{ts}"
            shutil.copy2(target, backup)
            print(f"backed up existing -> {backup}", file=sys.stderr)
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(one_line)
        print(f"wrote {len(verbs)} verbs -> {target}", file=sys.stderr)
    else:
        sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
