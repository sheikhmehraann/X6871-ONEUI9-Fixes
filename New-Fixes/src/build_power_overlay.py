#!/usr/bin/env python3
"""
Builds a standalone static AOSP RRO APK:
  X6871OneUI9PowerOverlay.apk (target: android, priority: 999)
Overrides power_profile.xml from the donor a07xddxx RRO so OneUI 9.0 reports
Infinix X6871's real 5000 mAh typical (4900 mAh rated) battery capacity
without modifying any donor APK.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

AAPT2 = os.environ.get("AAPT2_BIN", r"C:\FastbootFirmwareFlasher\ExtraTools\Apktool\aapt2.exe")
APKSIGNER = os.environ.get("APKSIGNER_JAR", r"C:\FastbootFirmwareFlasher\ExtraTools\Apktool\apksigner.jar")
JAVA = os.environ.get("JAVA_BIN", r"C:\FastbootFirmwareFlasher\ExtraTools\jre\bin\java.exe")
KEYTOOL = os.environ.get("KEYTOOL_BIN", r"C:\FastbootFirmwareFlasher\ExtraTools\jre\bin\keytool.exe")

MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.x6871.oneui9.power.overlay"
    android:versionCode="1"
    android:versionName="1.0">
    <application android:hasCode="false" />
    <overlay
        android:targetPackage="android"
        android:isStatic="true"
        android:priority="999" />
</manifest>
"""


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Failed ({r.returncode}): {' '.join(cmd)}\n{r.stdout}\n{r.stderr}")


def main() -> int:
    if len(sys.argv) != 4:
        print(f"Usage: {sys.argv[0]} <framework-res.apk> <power_profile.xml> <out.apk>", file=sys.stderr)
        return 2
    fwk = Path(sys.argv[1])
    xml = Path(sys.argv[2])
    out_apk = Path(sys.argv[3])
    out_apk.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="x6871_power_rro_") as td:
        t = Path(td)
        res_dir = t / "res" / "xml"
        res_dir.mkdir(parents=True)
        (res_dir / "power_profile.xml").write_bytes(xml.read_bytes())
        manifest = t / "AndroidManifest.xml"
        manifest.write_text(MANIFEST, encoding="utf-8")

        flata = t / "res.flata"
        run([AAPT2, "compile", "--dir", str(t / "res"), "-o", str(flata)])
        unsigned = t / "unsigned.apk"
        run([AAPT2, "link", "--manifest", str(manifest), "-I", str(fwk), "-o", str(unsigned), str(flata)])

        ks = t / "debug.jks"
        run([
            KEYTOOL, "-genkeypair", "-v",
            "-keystore", str(ks), "-storepass", "android",
            "-alias", "androiddebugkey", "-keypass", "android",
            "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
            "-dname", "CN=X6871,O=OneUI9,C=US",
        ])
        run([
            JAVA, "-jar", APKSIGNER, "sign",
            "--ks", str(ks), "--ks-pass", "pass:android",
            "--key-pass", "pass:android", "--ks-key-alias", "androiddebugkey",
            "--out", str(out_apk), str(unsigned),
        ])
    print("BUILT", out_apk, out_apk.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
