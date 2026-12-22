#!/usr/bin/env bash
# test-extract-spinner-verbs.sh - tests for claude/extract-spinner-verbs.py
#
# Each test builds a small fixture binary in a scratch directory and runs the
# extractor on it with --binary, so the real claude install is never touched;
# test_installed_claude reads (never writes) the installed claude instead.

set -o pipefail

REPO_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
readonly REPO_DIR
readonly EXTRACT="$REPO_DIR/claude/extract-spinner-verbs.py"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/test-extract-spinner-verbs.XXXXXX")
trap 'rm -rf "${WORK}"' EXIT
PASSED=0
FAILED=0

# ---- harness ---------------------------------------------------------------

# test_new NAME - set T to a new, empty test dir
test_new() {
  TEST="$1"
  T="$WORK/$1"
  unset SHOWN
  mkdir -p "$T"
}

# run CMD... - run CMD; stdout to $T/out, stderr to $T/err, status to RC
run() {
  "$@" > "$T/out" 2> "$T/err"
  RC=$?
}

# check NAME CMD... - count CMD succeeding as a pass; on the first failure in
# a test, also print the output of the last run
check() {
  local NAME="$1"
  shift
  if "$@"; then
    PASSED=$((PASSED + 1))
  else
    FAILED=$((FAILED + 1))
    echo "FAIL: $TEST: $NAME"
    [[ -n $SHOWN ]] || { SHOWN=1; sed 's/^/    /' "$T/out" "$T/err"; echo; }
  fi
}

rc_is() { [[ $RC -eq $1 ]]; }
out_is() { cmp -s "$T/out" "$1"; }
out_has_line() { grep -qxF -- "$1" "$T/out"; }
err_has() { grep -qF -- "$1" "$T/err"; }

# ---- fixtures --------------------------------------------------------------

# The verbs every fixture holds: 22, more than the extractor's minimum of 20,
# with the awkward shapes the real list has (hyphens, an apostrophe, a Latin-1
# letter).
VERBS=(
  Working Nesting "Beboppin'" Sautéing Topsy-turvying Razzle-dazzling Pondering
  Recombobulating Thinking Creating Pontificating Choreographing Moonwalking
  Simmering Deliberating Billowing Elucidating Finagling Warping Skedaddling
  Combobulating Forging
)

# expect_verbs FILE - write the verbs as the extractor prints them: one line,
# comma-separated, UTF-8
expect_verbs() {
  local IFS=,
  echo "${VERBS[*]}" > "$1"
}

# make_heap_image FILE - write a fixture modeled on the JavaScriptCore heap
# image that claude 2.1.341 and later ship instead of JS source: a pool of
# string bytes with no separators, then a table of 24-byte StringImpl entries
# (u32 refcount 1, u32 length, u64 virtual address of the bytes, u32 hash and
# flags, u32 0). The verbs are one run of the table with a non-verb inside it
# ("bge"); two non-verbs close each end, past which sits a verb-shaped string
# that must not be taken. "Razzle-dazzling" has the anchor's length, so its
# entry is a decoy the extractor must reject.
make_heap_image() {
  python3 -I - "$1" "${VERBS[@]}" <<'EOF'
import struct, sys
out, verbs = sys.argv[1], sys.argv[2:]
strings = ["Loading", "Brewed", "Churned"] + verbs[:1] + ["bge"] + verbs[1:] \
    + ["bor", "convo", "Thinking"]
strings = [s.encode("latin-1") for s in strings]
DELTA = 0x9750000 - 0x4c80000  # virtual address minus file offset
data = bytearray(b"\0" * 64)
addr = []
for s in strings:
    addr.append(len(data) + DELTA)
    data += s
data += b"\0" * (64 - len(data) % 8)
for s, a in zip(strings, addr):
    data += struct.pack("<IIQII", 1, len(s), a, 0x8c, 0)
data += b"\0" * 64
open(out, "wb").write(data)
EOF
}

# make_js_source FILE - write a fixture modeled on claude 2.1.337 and earlier:
# JS source holding the verbs as an array literal, Latin-1 escaped as \xNN
make_js_source() {
  local V Q=()
  for V in "${VERBS[@]}"; do
    Q+=("\"${V//é/\\xE9}\"")
  done
  local IFS=,
  printf 'var a=1;var Xq=[%s];function f(){}\n' "${Q[*]}" > "$1"
}

# ---- tests -----------------------------------------------------------------

test_heap_image() {
  test_new heap_image
  make_heap_image "$T/claude"
  expect_verbs "$T/expected"
  run "$EXTRACT" --binary "$T/claude"
  check "exit 0" rc_is 0
  check "the verbs of the run, in table order, and nothing else" out_is "$T/expected"
  check "reports the count" err_has "extracted ${#VERBS[@]} verbs"
}

# green control: the JS-source format the extractor already reads
test_js_source() {
  test_new js_source
  make_js_source "$T/claude"
  expect_verbs "$T/expected"
  run "$EXTRACT" --binary "$T/claude"
  check "exit 0" rc_is 0
  check "the verbs of the array" out_is "$T/expected"
}

# green control: a binary with no verb list in either format
test_no_verbs() {
  test_new no_verbs
  printf 'no verbs here\n' > "$T/claude"
  run "$EXTRACT" --binary "$T/claude"
  check "exit 2" rc_is 2
  check "says the extractor is out of date" err_has "this extractor is out of date"
}

# the fixtures model claude's real formats: check the installed claude too
# (skipped when there is none)
test_installed_claude() {
  test_new installed_claude
  command -v claude > /dev/null || { echo "SKIP: $TEST: no claude on PATH"; return; }
  run "$EXTRACT" --lines
  check "exit 0" rc_is 0
  check "finds a long-standing verb" out_has_line Recombobulating
}

# ---- main ------------------------------------------------------------------

TESTS=(test_heap_image test_js_source test_no_verbs test_installed_claude)
[[ $# -gt 0 ]] && TESTS=("$@")

for FN in "${TESTS[@]}"; do
  "$FN"
done
echo "checks: PASSED $PASSED, FAILED $FAILED"
[[ $FAILED -eq 0 ]]
