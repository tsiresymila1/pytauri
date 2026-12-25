#!/usr/bin/env bash
# Run on the emulator by android.yml, in the test project: the app, then what Android does to it.
set -euo pipefail
app=com.example.app
log() { adb logcat -d -v brief python:V pytauri:V AndroidRuntime:E '*:S' | grep -v 'avc:'; }
wait_for() { # wait_for SECONDS TEXT
  for _ in $(seq "$1"); do log | grep -q "$2" && return; sleep 1; done
  echo "::error::not in the logs after $1 s: $2"
  return 1
}
finish() {
  log | tee log.txt
  adb logcat -d -b crash | tail -60
  adb logcat -d -v time > full.txt
  adb exec-out screencap -p > screen.png
}
trap finish EXIT
start() { adb shell am start -n $app/pytauri.host.MainActivity; }

adb shell pm grant $app android.permission.POST_NOTIFICATIONS
adb logcat -c
adb shell am force-stop $app
start
wait_for 60 "the page is ready"
wait_for 60 "e2e: message 1" # from the process of the service to the app

# the user removes the app from the recent ones: the service goes on, alone
task=$(adb shell am stack list | grep "$app/" | grep -oE 'taskId=[0-9]+' | head -1 | cut -d= -f2)
adb shell input keyevent HOME
adb shell am stack remove "$task"
wait_for 60 "e2e: the service is over"

# opened again, then the style of the bars: Android creates the activity a second time
adb logcat -c
start
wait_for 60 "the page is ready"
adb logcat -c
adb shell cmd overlay enable --user 0 com.android.internal.systemui.navbar.threebutton
wait_for 60 "the page is ready"
adb shell pidof $app

if log | grep -E "failed|Traceback|FATAL"; then exit 1; fi
echo "e2e: OK"
