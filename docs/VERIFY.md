# Verification · Eddie TV 0.15.0

Version code 17. APK SHA-256

    fb66d0988ca913e48e08e636c7dc5ad0968e996d1aaa251c3a87a594ad3ee859

Verified v3 signing certificate and ZIP contents. TV layout needs a physical check.

# Verification · Eddie TV 0.14.0

Version code 16. APK SHA-256

    af0b7e619fdcf21fff3157663e4d06edb48ce2e6b87f4d330f4a8429760698dc

Verified v3 signature and matching signing certificate. Receiver compatibility and display power require a physical test.

## Verification · Eddie TV 0.13.0

Version code 15. APK SHA-256

    da08ebde7fcd72fe1ea35cbcd1c761f86d5a7b82dda890be13db13c45533e4d1

Verified v3 signature and matching certificate from 0.11.1. For a separate build, use your own signing key and pin the exact output digest. An in-place upgrade requires the existing signing identity. Physical installation, radio reception and display power require a live room test.

## Verification · Eddie TV 0.11.2

APK SHA-256

    7d27104bae9aff0d1f4d5202a317c45bf492b68c1d41726c3328f6229c3d590f

Version code 14, same signing certificate as 0.11.1. Verified APK signature, build metadata and ZIP extraction. Java and local MQTT tests passed, including repair progress, expiration, one-use authorization and late send failures. device hardware behavior still requires a live check.

## Verification · Eddie TV 0.11.1

APK SHA-256

    49dc3a4ea6dbbdc5a7958dc6df312465cc8696f3c11a6feea99e7b206e9dbe2f

Signing certificate SHA-256 matched to 0.10.0

    11df9482fbbfcf9cebd80e8edfbd66b65d4d8fdef4d99a40cd08b5e49370a262

Verified APK signature, manifest, active Home activity, shortcut service and compiled command strings. Ran Java logic tests and a local MQTT broker, including expiry, approval and duplicate checks. Ran Home Assistant Core 2026.12.3 with simulated devices, a loopback TLS ADB fixture, simulated Android settings and Chromium card tests. Actual device installation, Android permission behavior, remote focus, and physical button delivery require a live test.
