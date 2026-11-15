<p align="center"><img src="branding/pomegr_logo_1024.png" width="160" alt="Pomegr logo"></p>

# Pomegr

Pomegr is a web browser for VR headsets, built first for Meta Quest. Its main feature is the video player: any video on any site can be popped out into a screen that you can grab, move, tilt and resize freely. Flat, 180°, 360°, side-by-side and top-bottom videos are supported.

Pomegr uses Mozilla GeckoView as its web engine.

## Building

Requirements:

- JDK 21
- Android SDK and NDK (set `sdk.dir` in `local.properties`)
- Git submodules:

```bash
git submodule update --init --recursive
```

Build the Quest debug APK:

```bash
./gradlew assembleOculusvrArm64GeckoGenericDebug
```

The APK is written to `app/build/outputs/apk/`. Install it with `adb install -r <apk>`.

### Other headsets

The build has flavors for other OpenXR devices. They are not tested yet:

- **`oculusvr`**: Meta Quest
- **`aosp`**: generic AOSP/OpenXR devices (Magic Leap 2 and others)
- **`picoxr`**: Pico 4 / Neo 3
- **`lynx`**: Lynx R1
- **`spaces`**: Snapdragon Spaces (Lenovo A3)
- **`pfdmxr`**: PFDM YVR
- **`hvr`**, **`visionglass`**: Huawei (need SDKs that are not included in this repo)
- **`noapi`**: plain Android phone, for testing without a headset

Some platform SDKs go in `third_party/` (for example `third_party/OVRPlatformSDK/` for the Meta Platform SDK). The Quest `Generic` build does not need it.

### Debugging pages on the headset

Debug builds enable remote debugging. Forward the debugger socket and attach Firefox's `about:debugging` to `localhost:6080`:

```bash
adb forward tcp:6080 localabstract:com.pomegr.browser/firefox-debugger-socket
```

## Logo

The logo and every launcher icon are generated from code:

```bash
python3 branding/generate_logo.py      # writes the SVGs (run inside branding/)
python3 branding/make_assets.py        # regenerates every icon/bitmap in app/src
```

## License and credits

Pomegr is licensed under the [Mozilla Public License 2.0](LICENSE).

Pomegr is an independent fork of [Wolvic](https://github.com/Igalia/wolvic) by Igalia, which descends from Mozilla's Firefox Reality. Thanks to both projects. Pomegr is not affiliated with or endorsed by Igalia, Mozilla or Meta. Original copyright notices are kept in the source files, as the MPL requires.
