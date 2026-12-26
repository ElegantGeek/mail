#!/usr/bin/env bash
# steady.sh, with the arguments of forms.sh: whether the text cursor stays in sight while the magnifier shows it, with a
# finger that rests on the cursor's handle in a one-line field and in a message.
# shellcheck disable=SC1090
source <(sed '/^if \[\[ "\$look" == own \]\]; then$/,$d' "$(dirname "$0")/forms.sh")

rests() { # rests <name> <y of the line>
  local x y n pictures=()
  adb shell input tap "$(px $((wide - 60)))" "$2"; sleep 0.8; shot "$1-0-handle"
  if ! read -r x y < <(handles "$1-0-handle"); then note "FAIL: the cursor has no handle in the $1"; failed=1; return 1; fi
  adb shell "CLASSPATH=/data/local/tmp/touch.jar app_process / Touch down $x $y rest 250 to $((x + $(px 3))) $y 150 to $x $y 150 rest 14000 up" >> "$out/probe.log" 2>&1 &
  sleep 2.5
  for n in $(seq 10); do shot "$1-$n"; pictures+=("$out/$1-$n.png"); sleep "0.$((n * 3 % 7))"; done
  wait; sleep 0.4; shot "$1-lifted"
  python3 "$here/steady.py" "$density" "${pictures[@]}" | tee -a "$out/probe.log"
  return "${PIPESTATUS[0]}"
}

part "a field"
tap "$((wide - 42))" -115 3; sleep 2
line="$((top + $(px 186)))"; adb shell input tap "$(px $((wide / 2)))" "$line"; sleep 1.5
typed "alpha%sbeta%sgamma"; shot 10-typed
check "the cursor stays in sight in a field" rests subject "$line"
into_message 20-message
typed "delta%skappa%somega"; shot 21-typed
if read -r _ line < <(place_of 21-typed "*kappa*"); then
  check "and in a message" rests message "$line"
else note "FAIL: no words in the message"; failed=1; fi
check "no crash of the app" test -z "$(adb logcat -b crash -d | grep -F "$pkg")"
adb logcat -d > "$out/logcat.txt"
note "done, failed=$failed"
exit "$failed"
