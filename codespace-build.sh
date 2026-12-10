#!/usr/bin/env bash
# Build the 0.9.1 Chinese mod package on an Ubuntu box of your own (Codespaces, a VPS, WSL2).
# Same steps as .github/workflows/build-mods-091.yml, minus the Actions plumbing.
#
#   bash codespace-build.sh            # everything, ends with the APK path
#   JOBS=2 bash codespace-build.sh     # slower, less memory
#
# Prerequisites the script does not install: unzip, rsync, git, curl, python3, a JDK 25
# (`sdk install java 25-tem` on Codespaces) and ~35 GB of free disk.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
WS=${WS:-$HOME/starling-build}
MODS=${MODS:-"bridging ultimine appleskin jade shulker frontier supercam gamma"}
JOBS=${JOBS:-3}
export CARGO_BUILD_JOBS=$JOBS

export ANDROID_HOME=${ANDROID_HOME:-$HOME/android-sdk}
export ANDROID_SDK_ROOT=$ANDROID_HOME
export ANDROID_NDK_HOME=$ANDROID_HOME/ndk/28.2.13676358
export PATH=$HOME/.cargo/bin:$PATH

say() { printf '\n=== %s ===\n' "$*"; }
say "workspace $WS   mods: $MODS   jobs: $JOBS"
df -h "$WS" 2>/dev/null | tail -1 || df -h "$HOME" | tail -1
free -h

say "1/9 kit and keystore"
rm -rf /tmp/kit && mkdir -p /tmp/kit
unzip -o -q "$ROOT/kit091.zip" -d /tmp/kit
export SUNRISE_ANDROID_KEYSTORE=/tmp/kit/starling.keystore
export SUNRISE_ANDROID_KEY_ALIAS=starling
export SUNRISE_ANDROID_STORE_PASSWORD=starling123
export SUNRISE_ANDROID_KEY_PASSWORD=starling123

say "2/9 the 0.9.1 source"
mkdir -p "$WS" && cd "$WS"
if [ ! -d starling ]; then
  curl -L --retry 3 -o src.tar.gz "https://codeload.github.com/starling-client/starling/tar.gz/refs/tags/v0.9.1"
  tar xzf src.tar.gz
  mv starling-0.9.1 starling
fi
cd "$WS/starling"
[ -d .git ] || git init -q .
git checkout -q . 2>/dev/null || true

say "3/9 the patches"
for p in hanhua-091 hanhua-ui-091 jei-zh-091 mods-seed bugfix-091 mods-shipped-091 \
         mods-built-091 mods-merge-091 mods-targets-091 mods-tool-091; do
  if git apply --check "$ROOT/$p.patch" 2>/dev/null; then
    git apply "$ROOT/$p.patch"
    echo "applied $p"
  elif git apply --reverse --check "$ROOT/$p.patch" 2>/dev/null; then
    echo "already applied $p"
  else
    echo "FAILED $p"; exit 1
  fi
done

say "4/9 the smods"
mkdir -p mods
for id in $MODS; do
  src="$ROOT/mods-0.9.1/$id.smod"
  [ -f "$src" ] || src="$ROOT/mods/$id.smod"
  cp "$src" "mods/$id.smod"
done
ls -l mods/*.smod

say "5/9 rust"
if ! command -v cargo >/dev/null || [ ! -d "$HOME/.rustup/toolchains" ]; then
  bash tools/ci/rustup_install.sh --profile minimal --component rust-src --target aarch64-linux-android
fi
command -v cargo-ndk >/dev/null || cargo install cargo-ndk --version 3.5.4 --locked
rustc -V

say "6/9 android sdk (build-tools 35.0.0, platform 36, ndk 28.2.13676358)"
if [ ! -d "$ANDROID_HOME/cmdline-tools/latest" ]; then
  mkdir -p "$ANDROID_HOME/cmdline-tools"
  curl -L --retry 3 -o /tmp/cmdline.zip https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip
  unzip -q -o /tmp/cmdline.zip -d /tmp/cmdline
  mv /tmp/cmdline/cmdline-tools "$ANDROID_HOME/cmdline-tools/latest"
fi
yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --licenses >/dev/null 2>&1 || true
yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --install \
  "build-tools;35.0.0" "platforms;android-36" "ndk;28.2.13676358" >/dev/null
ls "$ANDROID_HOME/ndk"

say "7/9 stage the game"
staged=$(python3 tools/prebuilt_game.py stage "$WS/staging" --widen | tail -1)
rsync -a --delete --exclude .git --exclude target "$staged/" ./
ls functions.json internals.json loops.json
export SUNRISE_UNSTAGED_SOURCE="$WS/staging/stage-in"

say "8/9 mod api, patch tool, the mods themselves"
RUSTFLAGS="-C prefer-dynamic" python3 tools/android_native_sdk.py prepare
cargo build --release -q -p sunrise-native-build --bin sunrise-android-patch
export SUNRISE_ANDROID_PATCH="$PWD/target/release/sunrise-android-patch"
packages=()
for id in $MODS; do packages+=("mods/$id.smod"); done
RUSTFLAGS="-C prefer-dynamic" python3 tools/android_native_sdk.py mods native-libs "${packages[@]}" --profile fast
cat native-libs/native-mods.json

say "9/9 the APK"
export RUSTFLAGS="-C prefer-dynamic"
# The store's builds.json lists this commit, so its Compile works on the APK we ship.
export SUNRISE_ANDROID_BUILD_COMMIT=8eb271b31629aa7941618596b70ca93fc576fcb5
python3 packaging/android/build_apk.py --abi arm64-v8a --profile fast
apk=$(ls -t target/android/starling-*.apk | head -1)
cp "$apk" "$ROOT/Starling-0.9.1-汉化-模组包-一阶段v5.apk"
say "done: $ROOT/Starling-0.9.1-汉化-模组包-一阶段v5.apk"
ls -l "$ROOT/Starling-0.9.1-汉化-模组包-一阶段v5.apk"