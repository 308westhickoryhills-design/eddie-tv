#!/bin/bash
# Requires JDK, a desktop org.json jar, API 34 android.jar and Python
# with amqtt, paho-mqtt 2 and pwdlib[argon2,bcrypt].
set -eu
cd "$(dirname "$0")/.."
D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT
export CLASSPATH="$D:$JSON_JAR:$PWD/src/lib/paho.jar"
J="${PLATFORM:-$ANDROID_HOME/platforms/android-34/android.jar}"
compiler=(javac -source 8 -target 8)
if [[ -n "${ECJ:-}" ]]; then compiler=(java -jar "$ECJ" -proc:none -1.8); fi
"${compiler[@]}" -classpath "$CLASSPATH:$J" -d "$D" src/{Link,ShortcutGate,ControlGate,RestartGate,Gate,GateTest,Signal,SignalTest,Shelf,KeyRoute,Startup}.java tests/{Probe,ShortcutTest,ControlTest,ShelfTest,RouteTest}.java
for t in GateTest SignalTest ShelfTest RouteTest ControlTest ShortcutTest; do java "home.eddie.tv.pilot.$t"; done
python3 tests/test_broker.py
