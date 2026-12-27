#!/usr/bin/env bash
# Each of them has to fail, at the place it is about.
set -uo pipefail
for core in probe/cores/*.rs; do
  echo "##### $(basename "$core" .rs)"
  cp "$core" crates/i-slint-core/window.rs
  bash probe/one.sh
done
