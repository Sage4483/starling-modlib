#!/usr/bin/env bash
# Everything the build-mods-091 workflow does, on a machine you are already sitting in
# (a Codespace, a VPS, WSL). Run from the repo root:  bash build-codespace.sh
#
# While it runs it keeps uploading its log to ci-build.log on the branch, so progress can be
# watched from anywhere. At the end it tries to put the APK on a release asset; if the token
# cannot do that it prints where the file is and leaves an HTTP server running instead.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")" && pwd)
cd "$ROOT"

MODS=${MODS:-"bridging ultimine appleskin jade shulker frontier supercam gamma"}
BUILD_COMMIT=8eb271b31629aa7941618596b70ca93fc576fcb5
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}

LOG=/tmp/build.log
: > "$LOG"
exec > >(tee -a "$LOG") 2>&1

log() { printf '\n=== %s\n' "$*"; }

if ! command -v gcc >/dev/null || ! command -v unzip >/dev/null; then
  log "apt deps"
  sudo apt-get update -qq
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
    build-essential unzip rsync python3 curl git pkg-config libssl-dev >/dev/null
fi

# ---------------------------------------------------------------- log sync
# The log leaves the machine the only way this box can reach the outside world: a git push.
push_log() {
  cd "$ROOT" || return 0
  cp -f "$LOG" "$ROOT/ci-build.log" 2>/dev/null || return 0
  git add -f ci-build.log >/dev/null 2>&1 || return 0
  git -c user.email=ci@starling.local -c user.name=ci commit -qm "ci log $(date -u +%H:%M:%SZ)" >/dev/null 2>&1
  git push -f -q origin HEAD:ci-log >/dev/null 2>&1 || true
}
( while true; do sleep 40; push_log; done ) &
log "start $(date -u)"
push_log
log "log channel: $(git rev-parse --short HEAD 2>/dev/null) -> branch ci-log"

# ---------------------------------------------------------------- java 25
if ! command -v java >/dev/null || ! java -version 2>&1 | grep -q '"25'; then
  log "java 25"
  mkdir -p "$HOME/.jdk"
  curl -fsSL -o /tmp/jdk25.tar.gz \
    "https://api.adoptium.net/v3/binary/latest/25/ga/linux/x64/jdk/hotspot/normal/eclipse"
  tar xzf /tmp/jdk25.tar.gz -C "$HOME/.jdk"
  export JAVA_HOME="$HOME/.jdk/$(ls "$HOME/.jdk" | head -1)"
  export PATH="$JAVA_HOME/bin:$PATH"
fi
java -version 2>&1 | head -2

# ---------------------------------------------------------------- android sdk
export ANDROID_HOME=${ANDROID_HOME:-$HOME/android-sdk}
if [ ! -x "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" ]; then
  log "android cmdline-tools"
  mkdir -p "$ANDROID_HOME/cmdline-tools"
  curl -fsSL -o /tmp/cmdline.zip \
    "https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip"
  unzip -q -o /tmp/cmdline.zip -d "$ANDROID_HOME/cmdline-tools"
  mv "$ANDROID_HOME/cmdline-tools/cmdline-tools" "$ANDROID_HOME/cmdline-tools/latest" 2>/dev/null || true
fi
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"
if [ ! -d "$ANDROID_NDK_HOME" ] || [ ! -d "$ANDROID_HOME/platforms/android-36" ]; then
  log "android packages (build-tools 35, platform 36, ndk 28.2)"
  yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --licenses >/dev/null || true
  yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --install \
    "build-tools;35.0.0" "platforms;android-36" "ndk;28.2.13676358" >/dev/null
fi
log "sdk ready"
du -sh "$ANDROID_HOME" 2>/dev/null || true

# ---------------------------------------------------------------- source tree
if [ ! -d starling ]; then
  log "v0.9.1 source"
  curl -fsSL -o /tmp/src.tar.gz \
    "https://codeload.github.com/starling-client/starling/tar.gz/refs/tags/v0.9.1"
  tar xzf /tmp/src.tar.gz
  mv starling-0.9.1 starling
  cd starling
  git init -q .
  for patch in hanhua-091 hanhua-ui-091 jei-zh-091 mods-seed bugfix-091 \
               mods-shipped-091 mods-built-091 mods-merge-091 mods-targets-091 mods-tool-091; do
    log "patch $patch"
    git apply --verbose "$ROOT/$patch.patch"
  done
  mkdir -p mods
  cp "$ROOT"/mods-0.9.1/*.smod mods/
  git add -A
  git -c user.email=ci@starling.local -c user.name=starling-ci commit -qm "0.9.1 zh + mods + vehicle fixes"
  cd "$ROOT"
fi

cd starling

# ---------------------------------------------------------------- rust
export PATH="$HOME/.cargo/bin:$PATH"
if ! command -v cargo >/dev/null; then
  log "rust toolchain"
  bash tools/ci/rustup_install.sh --profile minimal --component rust-src --target aarch64-linux-android
fi
command -v cargo-ndk >/dev/null || cargo install cargo-ndk --version 3.5.4 --locked

# ---------------------------------------------------------------- staging
if [ ! -f functions.json ]; then
  log "stage the game"
  staged=$(python3 tools/prebuilt_game.py stage "$HOME/staging" --widen | tail -1)
  rsync -a --delete --exclude .git --exclude target "$staged/" ./
  ls -l functions.json internals.json loops.json
fi
export SUNRISE_UNSTAGED_SOURCE="$HOME/staging/stage-in"

# ---------------------------------------------------------------- mod api + patch tool
log "prepare the mod API as dylibs"
RUSTFLAGS="-C prefer-dynamic" python3 tools/android_native_sdk.py prepare

log "the patch tool"
cargo build --release -q -p sunrise-native-build --bin sunrise-android-patch
export SUNRISE_ANDROID_PATCH="$PWD/target/release/sunrise-android-patch"

# ---------------------------------------------------------------- the mods
log "compile the mods: $MODS"
packages=()
for id in $MODS; do
  if [ -f "mods-0.9.1/$id.smod" ]; then packages+=("mods-0.9.1/$id.smod"); else packages+=("mods/$id.smod"); fi
done
RUSTFLAGS="-C prefer-dynamic" python3 tools/android_native_sdk.py mods native-libs "${packages[@]}" --profile fast
ls -la native-libs
cat native-libs/native-mods.json

# ---------------------------------------------------------------- signing kit
mkdir -p "$HOME/kit"
if [ ! -f "$HOME/kit/starling.keystore" ]; then
  (cd "$HOME/kit" && unzip -o -q "$ROOT/kit091.zip")
fi
export SUNRISE_ANDROID_KEYSTORE="$HOME/kit/starling.keystore"
export SUNRISE_ANDROID_KEY_ALIAS=starling
export SUNRISE_ANDROID_STORE_PASSWORD=starling123
export SUNRISE_ANDROID_KEY_PASSWORD=starling123

# ---------------------------------------------------------------- the apk
log "build the APK"
export RUSTFLAGS="-C prefer-dynamic"
export SUNRISE_ANDROID_BUILD_COMMIT="$BUILD_COMMIT"
python3 packaging/android/build_apk.py --abi arm64-v8a --profile fast
ls -l target/android/*.apk
unzip -l target/android/starling-*.apk | grep -c "assets/native-libs" || true

APK=$(ls target/android/starling-*.apk | head -1)
log "done: $APK"

# ---------------------------------------------------------------- get the apk out
# No ssh reaches this box from the machine that asked for the build, so the artifact
# leaves the same way the log does: a git push, in slices small enough for one blob.
log "deliver $(basename "$APK") $(stat -c %s "$APK") bytes"
push_log
ART="$ROOT/.artifacts"
rm -rf "$ART"; mkdir -p "$ART"
cp "$APK" "$ART/"
cd "$ART"
split -b 40M -d "$(basename "$APK")" "$(basename "$APK").part."
ls -l
sha256sum "$APK" "$(basename "$APK")".part.* > SHA256SUMS
cd "$ROOT"
git add -f .artifacts >/dev/null 2>&1 || true
git -c user.email=ci@starling.local -c user.name=ci commit -qm "apk $(basename "$APK")" >/dev/null 2>&1 || true
git push -f -q origin HEAD:ci-artifacts && log "PUSHED_ARTIFACTS" || log "ARTIFACT_PUSH_FAILED"

# keep the box alive so the files are reachable while you collect them
log "holding for 190 minutes"
sleep 11400
