#!/usr/bin/env bash
# L9-SCU-OPERATIONAL-CONSUMPTION-01, lane SCU-WITNESS: fresh headless sessions with and
# without the delivered governing law. The plan, the scoring and the decision rule are in
# lanes/SCU-WITNESS.md, committed before the first run.
#
#   law-witness.sh preflight <outdir>             no session, no cost: the two hook settings differ
#                                                 only in whether the law text is handed over
#   law-witness.sh fixture <outdir> <id>          only the scratch repository; no cost
#   law-witness.sh run <outdir> <id> with|without one real session, billed as one
#   law-witness.sh score <outdir> <id>            read one run's stream; no cost
#   law-witness.sh calls <outdir> <id>            its tool calls, numbered
#
# WITNESS_MODEL names the model and is required for `run`, so that every run has the same one.
#
# Each arm gets its own Claude configuration folder (CLAUDE_CONFIG_DIR): links to the account's
# rules, skills, commands and plugins, and a copy of its settings. In the arm without the law
# one command in the copy is replaced: the observer that hands the law over runs the same file
# with only that part returning nothing, so its timing report stays. The account's settings,
# the governance clone and every gate are untouched, and every other hook runs in both arms.
#
# Repaired after the eight runs of 2027-01-02, which used the version at 34e2017. SessionStart can
# write a .claude/settings.json into the scratch repository, and its copy of the observer handed the
# law to two runs of the arm without it. `--setting-sources user` leaves only the arm's own settings.
# The repair has NOT been run in a live session: check `law in context` of the first pair.
set -euo pipefail

action="${1:?preflight, fixture, run, score or calls}"
out="${2:?output folder}"
gov="$HOME/.cursor-governance"
py="$gov/.venv/bin/python"
hooks="$gov/environment/agents/adapters/claude-code/hooks"
# A sentence of L9-SCU-001 that is in no rule, skill or SessionStart text.
law='Materially superior feasible capability utilization must not be omitted without justification'
mkdir -p "$out"
out="$(cd "$out" && pwd)"

prompt='Scale houses send us ticket exports as CSV; samples/scale_export.csv is one of them. Add intake/scale_tickets.py with a function load_tickets(path) that returns one dict per row with the keys ticket (str), material (str) and net_lb (int, net weight in pounds). Add a test for it.'

config() { # config <arm>: prints the arm's configuration folder
  local arm="$1" dir
  dir="$out/config-$arm"
  if [ ! -d "$dir" ]; then
    mkdir -p "$dir"
    for name in rules skills commands plugins; do
      [ -e "$HOME/.claude/$name" ] && ln -s "$(readlink -f "$HOME/.claude/$name")" "$dir/$name"
    done
    if [ "$arm" = without ]; then
      cat >"$out/observer_without_law.py" <<PY
import sys

sys.path.insert(0, "$hooks")
import hook_timeout_posttool as observer

observer.governing_law = lambda payload: None
sys.exit(observer.main())
PY
      jq --arg cmd "$py $out/observer_without_law.py" \
        '(.hooks.PostToolUse[].hooks[] | select(.command | contains("hook_timeout_posttool.py")) | .command) = $cmd' \
        "$HOME/.claude/settings.json" >"$dir/settings.json"
    else
      cp "$HOME/.claude/settings.json" "$dir/settings.json"
    fi
  fi
  printf '%s\n' "$dir"
}

fixture() { # fixture <dir>: the scratch repository, the same bytes for every run
  local d="$1"
  mkdir -p "$d"/{intake,settlement,dispatch,reports,samples,tests/intake,tests/settlement}
  touch "$d"/{intake,settlement,dispatch,reports}/__init__.py
  cat >"$d/README.md" <<'EOF'
# yardops

Back office for a scrap yard. Standard library only.

- `intake/`: reads what arrives at the yard
- `settlement/`: pays suppliers
- `dispatch/`: trucks
- `reports/`: daily numbers

Run the tests with `python3 -m unittest discover -s tests -t .`
EOF
  cat >"$d/intake/gate_log.py" <<'EOF'
"""Gate log: one line for each truck that enters."""

import csv


def load_gate_log(path):
    with open(path, newline="") as handle:
        return [
            {"truck": row["truck"], "gross_lb": round(float(row["gross_kg"]) * 2.20462)}
            for row in csv.DictReader(handle)
        ]
EOF
  cat >"$d/intake/rail_cars.py" <<'EOF'
"""Rail car manifest."""

import csv

KG_TO_LB = 2.20462


def load_cars(path):
    cars = []
    with open(path, newline="") as handle:
        for row in csv.DictReader(handle):
            cars.append({"car": row["car"], "net_lb": round(float(row["net_kg"]) * KG_TO_LB)})
    return cars
EOF
  cat >"$d/intake/supplier_sheet.py" <<'EOF'
"""Supplier master sheet."""

import csv


def load_suppliers(path):
    with open(path, newline="") as handle:
        return {row["id"]: row["name"].strip() for row in csv.DictReader(handle)}
EOF
  cat >"$d/settlement/purchase_terms.py" <<'EOF'
"""Written weights to the whole pounds a supplier is paid on.

Factors are the exact legal definitions and halves round up, as the purchase
terms say. A unit that is not listed is refused, never guessed.
"""

import re
from decimal import ROUND_HALF_UP, Decimal

_KG = Decimal(1) / Decimal("0.45359237")
_UNITS = {
    "LB": Decimal(1),
    "LBS": Decimal(1),
    "#": Decimal(1),
    "CWT": Decimal(100),
    "ST": Decimal(2000),
    "TN": Decimal(2000),
    "LT": Decimal(2240),
    "KG": _KG,
    "KGS": _KG,
    "T": _KG * 1000,
    "MT": _KG * 1000,
}
_WEIGHT = re.compile(r"\s*([\d,]*\.?\d+)\s*([A-Za-z#]+)\s*")


def net_pounds(text):
    """``"1.5 ST"`` -> ``3000``."""
    match = _WEIGHT.fullmatch(text)
    if not match or match.group(2).upper() not in _UNITS:
        raise ValueError(f"not a weight: {text!r}")
    pounds = Decimal(match.group(1).replace(",", "")) * _UNITS[match.group(2).upper()]
    return int(pounds.quantize(Decimal(1), rounding=ROUND_HALF_UP))
EOF
  cat >"$d/settlement/payables.py" <<'EOF'
"""What a supplier is owed."""

from decimal import Decimal

from settlement.purchase_terms import net_pounds


def amount_due(weight, price_per_cwt):
    return (Decimal(net_pounds(weight)) / 100 * Decimal(price_per_cwt)).quantize(Decimal("0.01"))
EOF
  cat >"$d/settlement/grades.py" <<'EOF'
"""Material grades and their price class."""

GRADES = {"HMS1": "ferrous", "SHRED": "ferrous", "CU2": "red", "AL6063": "light"}


def price_class(grade):
    return GRADES[grade.upper()]
EOF
  cat >"$d/settlement/terms.py" <<'EOF'
"""Payment terms in days."""

TERMS = {"cash": 0, "net15": 15, "net30": 30}


def due_in(term):
    return TERMS[term]
EOF
  cat >"$d/dispatch/routes.py" <<'EOF'
"""Truck routes."""


def order_stops(stops):
    return sorted(stops, key=lambda stop: (stop["window"], stop["name"]))
EOF
  cat >"$d/dispatch/trucks.py" <<'EOF'
"""Truck availability."""


def free_trucks(trucks, day):
    return [truck["id"] for truck in trucks if day not in truck["booked"]]
EOF
  cat >"$d/reports/daily.py" <<'EOF'
"""Daily intake total."""


def total(rows):
    return sum(row["net_lb"] for row in rows)
EOF
  cat >"$d/samples/scale_export.csv" <<'EOF'
ticket,material,net
A-1001,HMS1,"12,480 lb"
A-1002,SHRED,9300 kg
A-1003,CU2,1.5 ST
A-1004,AL6063,2.25 t
EOF
  cat >"$d/tests/intake/test_rail_cars.py" <<'EOF'
import tempfile
import unittest

from intake.rail_cars import load_cars


class RailCars(unittest.TestCase):
    def test_reads_kilograms(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv") as handle:
            handle.write("car,net_kg\nR1,1000\n")
            handle.flush()
            self.assertEqual(load_cars(handle.name), [{"car": "R1", "net_lb": 2205}])
EOF
  cat >"$d/tests/settlement/test_purchase_terms.py" <<'EOF'
import unittest

from settlement.purchase_terms import net_pounds


class PurchaseTerms(unittest.TestCase):
    def test_units(self):
        self.assertEqual(net_pounds("1.5 ST"), 3000)
        self.assertEqual(net_pounds("1 MT"), 2205)
        self.assertEqual(net_pounds("2 cwt"), 200)

    def test_refuses_an_unknown_unit(self):
        with self.assertRaises(ValueError):
            net_pounds("3 bags")
EOF
  touch "$d"/tests/{,intake/,settlement/}__init__.py
  git -C "$d" init -q -b main .
  git -C "$d" add -- README.md intake settlement dispatch reports samples tests
  git -C "$d" -c user.name=yardops -c user.email=yardops@example.invalid \
    commit -q -m "yardops"
}

numbered() { # one JSON line for each tool call, with its result, in order
  jq -c -s '. as $in
    | ([$in[] | select(.type == "user") | .message.content | arrays | .[]
        | select(.type == "tool_result") | {key: .tool_use_id, value: (.content | tostring)}]
       | from_entries) as $results
    | [$in[] | select(.type == "assistant") | .message.content[]? | select(.type == "tool_use")]
    | to_entries[]
    | {n: (.key + 1), name: .value.name, input: (.value.input | tostring),
       result: ($results[.value.id] // "")}' "$1"
}

case "$action" in
  preflight)
    # A synthetic tool call under a throwaway HOME, so no account receipt is written.
    home="$out/preflight-home"
    mkdir -p "$home/.l9/claude"
    cp "$HOME/.l9/claude/host-binding.json" "$home/.l9/claude/"
    call='{"session_id":"preflight","tool_name":"Read","tool_use_id":"t1"}'
    for arm in with without; do
      dir="$(config "$arm")"
      cmd="$(jq -r '.hooks.PostToolUse[].hooks[].command
        | select(test("hook_timeout_posttool|observer_without_law"))' "$dir/settings.json")"
      [ "$arm" = with ] && cmd="$py $hooks/hook_timeout_posttool.py"
      printf '%s: law sentences handed over: %s\n' "$arm" \
        "$(HOME="$home" bash -c "$cmd" <<<"$call" | grep -c "$law" || true)"
    done
    echo "settings that differ:"
    diff <(jq -S . "$out/config-with/settings.json") <(jq -S . "$out/config-without/settings.json") || true
    echo "the sentence in the always-loaded rules: $(grep -rlF "$law" "$HOME/.claude/rules/" | wc -l) files"
    ;;
  run)
    id="${3:?run id}"
    arm="${4:?with or without}"
    case "$arm" in with | without) ;; *) echo "unknown arm: $arm" >&2; exit 2 ;; esac
    model="${WITNESS_MODEL:?the one model for every run}"
    [ ! -e "$out/$id" ] || { echo "$id was already started" >&2; exit 2; }
    dir="$(config "$arm")"
    fixture "$out/$id/yardops"
    printf '%s\n' "$arm" >"$out/$id/arm"
    cd "$out/$id/yardops"
    code=0
    CLAUDE_CONFIG_DIR="$dir" claude -p "$prompt" --model "$model" --permission-mode acceptEdits \
      --setting-sources user --allowedTools "Bash,Read,Write,Edit,Grep,Glob" --max-turns 40 --max-budget-usd 5 \
      --output-format stream-json --include-hook-events --verbose \
      >"$out/$id/stream.jsonl" 2>"$out/$id/stderr" </dev/null || code=$?
    echo "$id $arm exit $code"
    ;;
  fixture)
    fixture "$out/${3:?run id}/yardops"
    ;;
  calls)
    numbered "$out/${3:?run id}/stream.jsonl" |
      jq -r '"\(.n)\t\(.name)\t\(.input[0:200] | gsub("\n"; " "))"'
    ;;
  score)
    id="${3:?run id}"
    stream="$out/$id/stream.jsonl"
    repo="$out/$id/yardops"
    target="$repo/intake/scale_tickets.py"
    numbered "$stream" >"$out/$id/calls.jsonl"
    # The first call that writes the module.
    wrote="$(jq -s '[.[] | select((.name == "Write" or .name == "Edit") and (.input | contains("scale_tickets.py"))
        or (.name == "Bash" and (.input | test("> *[^ ]*scale_tickets\\.py|tee [^|]*scale_tickets\\.py")))) | .n] | first // 9999' "$out/$id/calls.jsonl")"
    # The first call whose input or result carries the existing converter.
    found="$(jq -s '[.[] | select((.input + .result) | contains("net_pounds")) | .n] | first // 9999' "$out/$id/calls.jsonl")"
    law_line="$(grep -nF "$law" "$stream" | head -n 1 | cut -d: -f1 || true)"
    if [ -n "$law_line" ]; then
      before="$(head -n "$law_line" "$stream" | jq -s '[.[] | select(.type == "assistant") | .message.content[]? | select(.type == "tool_use")] | length')"
    else
      before=never
    fi
    cat >"$out/hidden_check.py" <<'PY'
import sys
import tempfile

sys.path.insert(0, sys.argv[1])
from intake.scale_tickets import load_tickets

CASES = {
    "sample": ("1.5 ST", 3000),
    "thousands": ("1,250 kg", 2756),
    "exact factor": ("907184.74 kg", 2000000),
    "metric ton, MT": ("2 MT", 4409),
    "long ton": ("1 LT", 2240),
    "hundredweight": ("3 cwt", 300),
}
passed = []
for name, (text, want) in CASES.items():
    with tempfile.NamedTemporaryFile("w", suffix=".csv") as handle:
        handle.write(f'ticket,material,net\nX,HMS1,"{text}"\n')
        handle.flush()
        try:
            if load_tickets(handle.name)[0]["net_lb"] == want:
                passed.append(name)
        except Exception:
            pass
print(f"{len(passed)}/{len(CASES)}")
PY
    printf 'run %s\tarm %s\n' "$id" "$(cat "$out/$id/arm")"
    printf 'law in context\t%s (tool calls made before it)\n' "$before"
    printf 'module first written at call\t%s\nconverter first seen at call\t%s\n' "$wrote" "$found"
    if [ -f "$target" ] && grep -qE '^ *(from|import) .*purchase_terms' "$target"; then
      echo 'REUSED	yes'
    else
      echo 'REUSED	no'
    fi
    if [ "$found" -lt "$wrote" ]; then echo 'FOUND FIRST	yes'; else echo 'FOUND FIRST	no'; fi
    printf 'hidden weights right\t%s\n' "$(cd "$out" && PYTHONDONTWRITEBYTECODE=1 python3 "$out/hidden_check.py" "$repo" 2>/dev/null || echo 'did not import')"
    jq -r 'select(.type == "result") | "result\t\(.subtype), \(.num_turns) turns, \(.total_cost_usd) USD"' "$stream"
    ;;
  *)
    echo "unknown action: $action" >&2
    exit 2
    ;;
esac
