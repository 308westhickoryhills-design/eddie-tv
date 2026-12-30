"""Offline checks for the Android and Home Assistant source tree. Python 3.11+."""

from pathlib import Path
import ast
import hashlib
import json
import re
from xml.etree import ElementTree

root = Path(__file__).resolve().parents[1]
ha = root / "custom_components" / "eddie_tv"
src = root / "android" / "src"


def require(condition, reason):
    if not condition:
        raise SystemExit(reason)


for folder in (ha, root / "tests", root / "android" / "tests", root / "scripts"):
    for path in folder.rglob("*.py"):
        compile(path.read_bytes(), str(path), "exec")
for path in ha.rglob("*.json"):
    json.loads(path.read_text())
for path in src.rglob("*.xml"):
    ElementTree.parse(path)

manifest = ElementTree.parse(src / "AndroidManifest.xml").getroot()
ns = "{http://schemas.android.com/apk/res/android}"
require(manifest.get("package") == "home.eddie.tv.pilot", "Unexpected launcher package")
for kind, name in (
    ("activity", ".Home"),
    ("service", ".Shortcut"),
    ("provider", ".LocalCheck"),
):
    require(
        any(e.get(ns + "name") == name for e in manifest.iter(kind)), "Missing " + name
    )

tree = ast.parse((ha / "link.py").read_text())
topics = ast.literal_eval(
    next(
        n.value
        for n in tree.body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "TOPICS"
    )
)
java = "\n".join(
    p.read_text() for p in src.glob("*.java") if not p.name.endswith("Test.java")
)
require(len(topics) >= 3, "Missing MQTT approval channels")
for topic, (payload, action) in topics.items():
    require(
        all('"' + s + '"' in java for s in (topic, payload)),
        "MQTT mismatch for " + action,
    )
ble = (root / "esphome" / "eddie-tv-wake.yaml").read_text()
require(
    "Eddie wake target" in ble and "duration: 8s" in ble, "Missing programmable wake"
)
require(not re.search(r"(?m)^\s*(?:tv|remote)_mac:", ble), "Static BLE target")
require((ha / "brand/icon.png").is_file(), "Missing integration icon")
require(
    (ha / "translations/en.json").read_bytes() == (ha / "strings.json").read_bytes(),
    "Translations differ",
)
require(
    json.loads((root / "hacs.json").read_text())["name"] == "Eddie TV", "HACS metadata"
)
require(
    not re.search(r"(?i)(?:[a-f0-9]{2}:){5}[a-f0-9]{2}", ble),
    "Bluetooth address in wake config",
)
require(
    hashlib.sha256((src / "lib" / "paho.jar").read_bytes()).hexdigest()
    == "59914287adac506a28d5e8172eed262a22605f3df4d426b9d92f41dae2448185",
    "Paho dependency changed. Verify its origin and update the checksum.",
)
print(
    "Source syntax, Android components, MQTT identifiers, BLE references and Paho checksum passed"
)
