#!/bin/bash
# build.sh TREE TARGET...: the app's Rust half as one library per system, with the crates of the repository in TREE.
# Made on Linux: only linking it needs Apple's SDK.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; tree="$(cd "$1" && pwd)"; shift
lib="$PWD/lib"; mkdir -p "$lib"
rm -rf "$RUNNER_TEMP/app"; cp -R "$here/app" "$RUNNER_TEMP/app"
for crate in i-slint-backend-winit winit i-slint-renderer-software i-slint-core i-slint-compiler slint vtable fontique parley parley_engine; do
  [ ! -d "$tree/crates/$crate" ] || echo "$crate = { path = \"$tree/crates/$crate\" }" >> "$RUNNER_TEMP/app/Cargo.toml"
done
cp "$tree/Cargo.lock" "$RUNNER_TEMP/app/Cargo.lock"
cp "$tree/resources/fonts/google-sans-flex/GoogleSansFlex-VariableFont_slnt,wdth,wght.ttf" "$RUNNER_TEMP/app/app.ttf"
cd "$RUNNER_TEMP/app"; tail -11 Cargo.toml
for target in "$@"; do
  cargo rustc --lib --target "$target" --target-dir "$RUNNER_TEMP/target" -- --print native-static-libs 2>&1 | tee "$RUNNER_TEMP/build.log"
  sed -nE 's/.*native-static-libs: //p' "$RUNNER_TEMP/build.log" | tail -1 > "$lib/$target.flags"
  [ -s "$lib/$target.flags" ]
  cp "$RUNNER_TEMP/target/$target/debug/libletters.a" "$lib/$target.a"
done
# Which text library went in, and how it is told a text's size.
command grep -A 1 -E '^name = "(parley|parley_engine|harfrust|i-slint-core|skia-safe)"' Cargo.lock
ls -la "$lib"
