#!/usr/bin/env bash
# Typed filesystem contracts used by governance wiring.
# shellcheck shell=bash

path_realpath() {
  python3 - "$1" <<'PY'
import os
import sys

print(os.path.realpath(os.path.expanduser(sys.argv[1])))
PY
}

