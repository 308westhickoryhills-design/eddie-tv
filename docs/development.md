# Development

Run commands from the repository root on Linux. The source tree is sufficient for development. An in-place release build needs the original Android signing key. Never commit it or paste its password in a command line.

## Quick checks

```sh
python3 scripts/check.py
```

## Home Assistant

Use Python 3.14 in an isolated environment. The tests start a temporary Home Assistant on loopback and simulate the devices. The TLS fixture requires OpenSSL. The browser test can use an installed Chromium via the CHROME environment variable.

```sh
python3.14 -m venv .venvs/ha
.venvs/ha/bin/python -m pip install -r tests/requirements.txt
.venvs/ha/bin/python -m playwright install chromium
(
  cd tests
  for suite in transport loopback accessibility core browser
  do
    ../.venvs/ha/bin/python "$suite.py" || exit 1
  done
)
```

## Android and MQTT

Use a JDK, Android SDK platform 34, build tools 34.0.0 and a desktop org.json 20240303 JAR. Set ANDROID_HOME and JSON_JAR to absolute paths. Set ECJ to the Eclipse compiler JAR if javac is unavailable. The local broker tests use an independent Python environment.

```sh
python3.12 -m venv .venvs/broker
.venvs/broker/bin/python -m pip install -r android/tests/requirements.txt
PATH="$PWD/.venvs/broker/bin:$PATH" bash android/tests/run.sh
```

## Signed release

Increment the Android version code before distributing a newer APK. Keep the application ID, Home activity, shortcut service and original signing certificate stable. Update the display versions and the dashboard cache suffix with each coordinated release. Supply KEYSTORE as an absolute path and KSPASS through a local secret manager. Run `bash android/src/build.sh` and verify the signing certificate against [the original release](VERIFY.md). The APK is ignored by Git. Publish signed artifacts separately after review.

On the actual Xiaomi verify Home after reboot, Back, TV to TiviMate, shortcut service connection, the Manage apps link test, dashboard input, and wake after extended standby. Keep the previous working files until those checks pass.
