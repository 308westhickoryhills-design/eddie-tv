#!/bin/bash
set -eu
cd "$(dirname "$0")"
T="${TOOLS:-$ANDROID_HOME/build-tools/34.0.0}"
J="${PLATFORM:-$ANDROID_HOME/platforms/android-34/android.jar}"
D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT
mkdir "$D/classes"
if [ -n "${ECJ:-}" ]; then
 java -jar "$ECJ" -proc:none -1.8 -classpath "$J:lib/paho.jar" -d "$D/classes" Main.java Gate.java Signal.java Prefs.java Agent.java Link.java Boot.java Setup.java Launch.java Tools.java Admin.java Lake.java Room.java Shelf.java Home.java Center.java Shortcut.java KeyRoute.java Startup.java RestartGate.java LocalCheck.java ControlGate.java Manager.java ShortcutGuard.java ShortcutGate.java
else
 javac -source 8 -target 8 -classpath "$J:lib/paho.jar" -d "$D/classes" Main.java Gate.java Signal.java Prefs.java Agent.java Link.java Boot.java Setup.java Launch.java Tools.java Admin.java Lake.java Room.java Shelf.java Home.java Center.java Shortcut.java KeyRoute.java Startup.java RestartGate.java LocalCheck.java ControlGate.java Manager.java ShortcutGuard.java ShortcutGate.java
fi
"$T/aapt2" compile --dir res -o "$D/res.zip"
"$T/aapt2" link -I "$J" --manifest AndroidManifest.xml -o "$D/app.apk" "$D/res.zip"
"$T/d8" --min-api 30 --lib "$J" --output "$D" "$D"/classes/home/eddie/tv/pilot/*.class lib/paho.jar
python3 - "$D" <<'PYTHON'
import sys,zipfile
d=sys.argv[1]
with zipfile.ZipFile(d+"/app.apk","a") as z, zipfile.ZipFile("lib/paho.jar") as p:
 z.write(d+"/classes.dex","classes.dex")
 for name in p.namelist():
  if (name.startswith("META-INF/services/") and not name.endswith("/")) or name.endswith(".properties") and name.startswith("org/"):
   z.writestr(name,p.read(name))
PYTHON
"$T/zipalign" -f 4 "$D/app.apk" "$D/aligned.apk"
"$T/apksigner" sign --ks "$KEYSTORE" --ks-pass env:KSPASS --out Eddie-TV-0.14.0.apk "$D/aligned.apk"
"$T/apksigner" verify --verbose Eddie-TV-0.14.0.apk
