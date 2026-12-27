#!/bin/bash
# Photographs the rows on this Mac and in a simulated iPhone, as main sets them (before) and with the change (after).
# before/ and after/ hold the libraries from the build jobs.
set -u
here="$(cd "$(dirname "$0")" && pwd)"; out="$PWD/out"; mkdir -p "$out"; chmod 777 "$out"
pages="regular medium semibold bold scripts own"
sw_vers | tee "$out/machine.txt"; xcodebuild -version | tee -a "$out/machine.txt"
for who in before after; do
  mac="$RUNNER_TEMP/$who/mac/Letters.app/Contents"; phone="$RUNNER_TEMP/$who/phone/Letters.app"; mkdir -p "$mac/MacOS" "$phone"
  # shellcheck disable=SC2046
  xcrun --sdk macosx clang -target arm64-apple-macos12.0 -fobjc-arc -Wno-deprecated-declarations "$here/app/src/native.m" \
    "$who/aarch64-apple-darwin.a" -o "$mac/MacOS/letters" $(cat "$who/aarch64-apple-darwin.flags") -framework AppKit -framework CoreText -framework QuartzCore || exit 1
  cp "$here/app/Mac.plist" "$mac/Info.plist"; codesign --force --sign - "$RUNNER_TEMP/$who/mac/Letters.app" || exit 1
  # shellcheck disable=SC2046
  xcrun --sdk iphonesimulator clang -target arm64-apple-ios17.0-simulator -fobjc-arc -Wno-deprecated-declarations "$here/app/src/native.m" \
    "$who/aarch64-apple-ios-sim.a" -o "$phone/letters" $(cat "$who/aarch64-apple-ios-sim.flags") -framework UIKit -framework CoreText -framework QuartzCore || exit 1
  cp "$here/app/Info.plist" "$phone/"; codesign --force --sign - "$phone" || exit 1
done
wait_for() { # FILE SECONDS
  for _ in $(seq "$2"); do [ ! -e "$1" ] || return 0; sleep 1; done; echo "nothing in $1 after $2 s"; return 1
}
runtime=$(xcrun simctl list runtimes -j | python3 -I -c 'import json,sys; r=[x for x in json.load(sys.stdin)["runtimes"] if x["isAvailable"] and x["name"].startswith("iOS")]; r.sort(key=lambda x:[int(n) for n in x["version"].split(".")]); print(r[-1]["identifier"])')
type=$(xcrun simctl list devicetypes | sed -nE 's/.*\((com\.apple\.CoreSimulator\.SimDeviceType\.iPhone-1[67])\)$/\1/p' | tail -1)
echo "$runtime $type" | tee -a "$out/machine.txt"
device=$(xcrun simctl create letters "$type" "$runtime") || exit 1
xcrun simctl boot "$device" &
for who in before after; do
  for page in $pages; do
    to="$out/mac-$who/$page"; mkdir -p "$to"
    OUT="$to" PAGE="$page" "$RUNNER_TEMP/$who/mac/Letters.app/Contents/MacOS/letters" > "$to/said.txt" 2>&1 & pid=$!
    wait_for "$to/done" 60; sleep 1
    screencapture -x -t png "$to/page.png"; kill "$pid"; wait "$pid" 2>/dev/null
  done
done
# Which of the system's fonts have a design for each size.
python3 -I "$here/fonts.py" /System/Library/Fonts /Library/Fonts /System/Library/PrivateFrameworks/FontServices.framework > "$out/fonts-mac.txt" 2>&1
root=$(xcrun simctl list runtimes -j | R="$runtime" python3 -I -c 'import json,os,sys; print(next(x["bundlePath"] for x in json.load(sys.stdin)["runtimes"] if x["identifier"]==os.environ["R"]))')/Contents/Resources/RuntimeRoot
python3 -I "$here/fonts.py" "$root/System/Library/Fonts" "$root/System/Library/PrivateFrameworks/FontServices.framework" > "$out/fonts-phone.txt" 2>&1
xcrun simctl bootstatus "$device" -b | tail -1
for who in before after; do
  xcrun simctl install "$device" "$RUNNER_TEMP/$who/phone/Letters.app" || exit 1
  for page in $pages; do
    to="$out/phone-$who/$page"; mkdir -p "$to"; chmod 777 "$to"
    SIMCTL_CHILD_OUT="$to" SIMCTL_CHILD_PAGE="$page" xcrun simctl launch --terminate-running-process "$device" test.letters
    wait_for "$to/done" 240; sleep 3
    xcrun simctl io "$device" screenshot "$to/page.png" 2>&1 | tail -1
  done
done
find "$out" -name log.txt -size +0 | wc -l
cat "$out"/{mac,phone}-{before,after}/regular/log.txt
