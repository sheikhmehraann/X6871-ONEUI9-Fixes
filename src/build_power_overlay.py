#!/usr/bin/env python3
"""
Builds a standalone static AOSP RRO APK:
  X6871OneUI9PowerOverlay.apk (target: android, priority: 999)
Overrides power_profile.xml so OneUI 9.0 reports Infinix X6871's real
5000 mAh typical (4900 mAh rated) battery capacity.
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


CONFIG_XML = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <bool name="config_automatic_brightness_available">true</bool>
    <bool name="config_dynamic_automatic_brightness_available">false</bool>
    <bool name="config_nightDisplayAvailable">true</bool>
    <bool name="config_dozeAlwaysOnDisplayAvailable">true</bool>
    <bool name="config_dozeAlwaysOnEnabled">true</bool>
    <bool name="config_dozeAfterScreenOff">true</bool>
    <string name="config_dozeComponent">com.android.systemui/com.android.systemui.doze.DozeService</string>
    <string name="config_displayLightSensorType">android.sensor.light</string>
    <dimen name="config_screenBrightnessSettingMinimumFloat">0.004</dimen>
    <dimen name="config_screenBrightnessSettingMaximumFloat">1.0</dimen>
    <dimen name="config_screenBrightnessSettingDefaultFloat">0.2</dimen>
    <integer name="config_screenBrightnessSettingMinimum">1</integer>
    <integer name="config_screenBrightnessSettingMaximum">255</integer>
    <integer name="config_screenBrightnessSettingDefault">51</integer>
    <integer name="config_screenBrightnessExtendedMaximum">255</integer>
    <integer name="config_screenBrightnessDoze">10</integer>
    <integer name="config_defaultPeakRefreshRate">120</integer>
    <integer name="config_defaultRefreshRate">60</integer>
    <integer-array name="config_availableColorModes">
        <item>0</item>
        <item>7</item>
        <item>9</item>
    </integer-array>
    <integer-array name="config_screenBrightnessBacklight">
        <item>1</item>
        <item>255</item>
    </integer-array>
    <integer-array name="config_screenBrightnessNits">
        <item>2</item>
        <item>550</item>
    </integer-array>
    <integer-array name="config_screenBrightnessNitsPrivacy">
        <item>2</item>
        <item>550</item>
    </integer-array>
    <integer-array name="config_autoBrightnessLevels">
        <item>6</item>
        <item>18</item>
        <item>34</item>
        <item>82</item>
        <item>128</item>
        <item>256</item>
        <item>384</item>
        <item>512</item>
        <item>768</item>
        <item>900</item>
        <item>1536</item>
        <item>2000</item>
        <item>2560</item>
        <item>3148</item>
        <item>4475</item>
        <item>5000</item>
    </integer-array>
    <integer-array name="config_autoBrightnessDisplayValuesNits">
        <item>15</item>
        <item>35</item>
        <item>63</item>
        <item>91</item>
        <item>97</item>
        <item>100</item>
        <item>141</item>
        <item>151</item>
        <item>161</item>
        <item>175</item>
        <item>181</item>
        <item>193</item>
        <item>243</item>
        <item>291</item>
        <item>352</item>
        <item>500</item>
        <item>550</item>
    </integer-array>
</resources>
"""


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
        val_dir = t / "res" / "values"
        res_dir.mkdir(parents=True)
        val_dir.mkdir(parents=True)
        (res_dir / "power_profile.xml").write_bytes(xml.read_bytes())
        (val_dir / "config.xml").write_text(CONFIG_XML, encoding="utf-8")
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
