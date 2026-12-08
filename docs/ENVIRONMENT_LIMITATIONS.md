# Environment limitations

Audit of the build/dev VM used for automated development, performed in
Phase 0 (2026-12-08). Re-run the commands below when the environment changes.

## Host

| Item | Value |
|---|---|
| OS | Ubuntu 22.04.5 LTS, Linux 6.8 (x86_64, AWS) |
| CPU / RAM / Disk | 2 vCPU, 7.8 GiB RAM, ~113 GiB free |
| GPU | None |
| KVM | `/dev/kvm` present (Android emulator possible) |

## Toolchains

| Tool | Pre-installed | Status after Phase 0 | How |
|---|---|---|---|
| Python 3.12 | No (system has 3.10.12) | **3.12.16** | `uv python install 3.12` (uv 0.13.13 via `pip install --user uv`) |
| Flutter / Dart | No | **Flutter 3.50.2 stable, Dart 3.14.2** | Official tarball → `~/sdks/flutter` |
| Android SDK | No | **cmdline-tools, platform-tools, platforms 35/36, build-tools 28.0.3/35.0.0/36.0.0** | `sdkmanager` → `~/sdks/android`; licenses accepted |
| JDK | Yes | OpenJDK 17.0.21 | system |
| Docker / Compose | Yes | Docker 29.10.0, Compose v5.8.0 | system |
| Git / gh | Yes | git 2.56.1, gh 2.78.0 | system |
| PostgreSQL / Redis (host) | No | Not installed | Run via Docker Compose (Phase 1) |
| Node.js | No | Not installed | Not required |
| Xcode / iOS SDK / CocoaPods | **No — Linux host** | **Unavailable** | Requires macOS |
| Fastlane | No | Not installed | Install in Phase 8 (Ruby gem) or run in CI |

## Limitations and mitigations

1. **No macOS / Xcode.** iOS builds, iOS Simulator runs, `pod install`,
   ARKit/LiDAR code paths, `AVSpeechSynthesizer` behaviour and TestFlight
   uploads cannot be built or verified here. Mitigation: iOS configuration
   (Info.plist, PrivacyInfo.xcprivacy, Swift platform channels, Fastlane
   `ios testflight` lane) is authored and statically reviewed; a GitHub
   Actions `macos-latest` job (Phase 8) or a macOS dev machine must perform
   the iOS build. Any iOS claim in `PROGRESS.md` will state whether it was
   built.
2. **No physical devices.** Camera, IMU, torch, thermal state, ARCore depth,
   real TTS/haptics and on-device latency cannot be measured on this VM.
   The Android emulator (KVM available) can run UI and accessibility flows
   but its camera/ARCore/latency numbers are not representative. Phase 7
   latency budgets therefore require a real reference device; results from
   the emulator or host will be labelled as such.
3. **No GPU.** Self-hosted VLM (vLLM/Ollama with Qwen VL / Gemma) cannot be
   run at realistic speed here. Backend tests use a CI-only, explicitly
   labelled mock VLM adapter; real-model evaluation requires a GPU host.
   PaddleOCR CPU inference is possible for functional tests.
4. **Package-registry rate limits.** During Phase 0, Docker Hub
   (`registry-1.docker.io`) and Maven Central (`repo.maven.apache.org`)
   returned HTTP 429 (Too Many Requests) to this VM's shared egress IP.
   - Gradle: worked around with a **host-only** init script
     (`~/.gradle/init.d/maven-central-mirror.gradle`, not committed) that
     routes Maven Central to Google's official mirror
     `https://maven-central.storage-download.googleapis.com/maven2/`. With it
     the Android debug APK builds (see `PROGRESS.md`). The repo build files
     are unchanged, so CI uses the normal repositories.
   - Docker Hub: `docker pull` was rate-limited; Phase 1 will retry with
     back-off or use `mirror.gcr.io` / `public.ecr.aws` image mirrors.
5. **Store credentials.** No Apple Developer / Google Play accounts, signing
   keys or API keys are available; release signing and store upload are
   configured as templates that read secrets from env/CI secrets.

## Environment setup used

```bash
export PATH="$HOME/.local/bin:$HOME/sdks/flutter/bin:$PATH"
export ANDROID_HOME="$HOME/sdks/android"
flutter config --android-sdk "$ANDROID_HOME"
```
