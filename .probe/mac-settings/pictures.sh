#!/usr/bin/env bash
# Apple's own Settings in four languages and other programs with a sidebar, as
# they open. The names of the rows show how the system sets long ones.
set -uo pipefail
mkdir -p out
sw_vers | tee out/system.txt
swiftc -O .probe/mac-settings/windows.swift -o windows || exit 1
system_profiler SPDisplaysDataType | grep -i -E "resolution|looks like" | tee -a out/system.txt

# Photographs the frontmost window of a program once it has one.
take() {
  local program=$1 name=$2 seconds=0 place
  while ! ./windows "$program" | grep -q .; do
    seconds=$((seconds + 1))
    if [ "$seconds" -gt 100 ]; then
      echo "$name: no window"
      screencapture -x -t png "out/$name-screen.png"
      return 1
    fi
    sleep 1
  done
  sleep 5
  place=$(./windows "$program" | head -n 1)
  echo "$name: after $seconds s window $place" | tee "out/$name.txt"
  screencapture -x -o -l "${place%% *}" -t png "out/$name.png"
  screencapture -x -t png "out/$name-screen.png"
  ./windows --rows "$program" > "out/$name-rows.txt" 2>&1
  echo "$name: $(wc -l < "out/$name-rows.txt") elements"
}

for language in en ru fr de; do
  defaults write -g AppleLanguages "($language)"
  killall "System Settings" 2>/dev/null
  sleep 2
  open -b com.apple.systempreferences
  take com.apple.systempreferences "settings-$language"
done
killall "System Settings" 2>/dev/null
for language in en ru; do
  defaults write -g AppleLanguages "($language)"
  killall Finder
  sleep 3
  for _ in $(seq 40); do open "$HOME" 2>/dev/null && break; sleep 1; done
  take com.apple.finder "finder-$language"
done
defaults write -g AppleLanguages "(en)"
open -b com.apple.FontBook
take com.apple.FontBook font-book
ls -la out
