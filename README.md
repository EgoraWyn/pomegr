<p align="center"><img src="branding/pomegr_logo_1024.png" width="140" alt="Pomegr logo"></p>

<h1 align="center">Pomegr</h1>

<p align="center">A web browser for VR headsets with an advanced video player.</p>

Pomegr is a fork of [Wolvic](https://github.com/Igalia/wolvic), the open source VR browser by Igalia, which continues Mozilla's Firefox Reality. The browser underneath is their work. This fork adds its own video player, privacy defaults, backgrounds and name, and is made for the Meta Quest first.

Work in progress: there is no release yet, but you can [build it yourself](#building).

![The home page in front of the Dusk background](docs/home-dusk.jpg)

| The video player | The Night background |
|---|---|
| ![A video on its own screen with the control bar](docs/video-player.jpg) | ![The home page at night](docs/home-night.jpg) |

<sub>Screenshots from the emulator build.</sub>

## Why

In a VR browser, a video usually stays inside a flat window. Pomegr opens the video of almost any website in its own player: you can grab the screen, move, turn and tilt it freely, resize it, and switch between flat, 180°, 360° and 3D video.

## What this fork adds

**Video player**
- Every fullscreen video opens on a screen you can move freely: hold the grip button to grab it, use the thumbstick to resize it.
- Flat, 180° and 360° video, mono or stereo (side by side and top-bottom). The format is guessed from the page and can be changed in the menu.
- The screen or the control bar can be locked to your view.
- A small built-in extension talks to the page's own `<video>` element, so the timeline, seeking and volume also work on sites that don't support media controls.
- The player's texture uses the video's real resolution, with the headset's own sharpening and a 120 Hz refresh rate while a video plays.

**Browsing**
- Websites open in their desktop version, at a page width you can choose (800 to 1920 pixels).
- uBlock Origin is installed on first start.

**Privacy**
- Telemetry, crash uploads, announcements, partner content and the location lookup of the original are removed or turned off.

**Backgrounds**
- Two new surroundings, *Dusk* and *Night*, rendered for this project at four times the pixels of the old ones. They are drawn by the headset's compositor, so they take no rendering time from the browser.

## Building

You need JDK 21 and the Android SDK with its NDK. Set `sdk.dir` in `local.properties`, then:

```bash
git submodule update --init --recursive
./gradlew assembleOculusvrArm64GeckoGenericDebug
```

The APK is written to `app/build/outputs/apk/`. Install it with `adb install -r <apk>`. Mozilla's web engine, GeckoView, is downloaded ready-made, so nothing has to be compiled for it.

**Without a headset:** the `noapi` flavor runs on a normal Android device or emulator and shows the same 3D scene with on-screen buttons to move around.

```bash
./gradlew assembleNoapiX64GeckoGenericDebug
./gradlew testNoapiX64GeckoGenericDebugUnitTest    # unit tests
```

The flavors for other headsets (`aosp`, `picoxr`, `lynx`, `spaces`, `pfdmxr`, `hvr`, `visionglass`) come from Wolvic.

**Debugging web pages on the headset:** debug builds open a remote debugging socket. Forward it and connect Firefox's `about:debugging` to `localhost:6080`:

```bash
adb forward tcp:6080 localabstract:com.pomegr.browser/firefox-debugger-socket
```

## Finding your way around

Changes made by this fork are marked with a `pomegr:` comment in the files that come from Wolvic.

| Part | Where |
|---|---|
| Video screen: grabbing, resizing, projections | `app/src/main/cpp/VRVideo.cpp`, `BrowserWorld.cpp` |
| Compositor layers (OpenXR) | `app/src/openxr/cpp/OpenXRLayers.cpp` |
| Video bridge extension | `app/src/gecko/assets/extensions/video_bridge` |
| Background loading | `app/src/main/cpp/Skybox.cpp` |

The logo, icons and backgrounds are all made by scripts:

```bash
cd branding
python3 generate_logo.py && python3 make_assets.py      # logo and every icon

cd backgrounds                                          # needs Blender and a GPU, numpy and Pillow
blender -b --factory-startup --python render_lake.py -- dusk /tmp/lake
python3 make_backgrounds.py /tmp/lake dusk              # same again with "night"
```

## License and credits

Pomegr is licensed under the [Mozilla Public License 2.0](LICENSE), like the projects it is based on. Thank you to Igalia for [Wolvic](https://github.com/Igalia/wolvic) and to Mozilla for Firefox Reality and GeckoView. The original copyright notices are kept in the source files.

Pomegr is an independent project. It is not affiliated with or endorsed by Igalia, Mozilla or Meta.
