## 这个包是什么

Starling 0.9.2 的纯汉化包，**修掉了"官方编译源无法使用"**的那个问题。上游 `v0.9.2` 源码 + 三份汉化补丁 + 一份修手机端取源的补丁 + 四款中文字体。没塞任何模组，没动内核玩法逻辑。

用官方 arm64 配方编译（`tools/android_native_sdk.py prepare` + `RUSTFLAGS=-C prefer-dynamic` + `build_apk.py --abi arm64-v8a --profile fast`），官方动态库齐全，15 个 `.so`。

包名 `io.github.juanluci.starling`，versionName `0.9.2`，versionCode `16`，minSdk 26，签名 `CN=Starling ZH`（和之前几个汉化包同一张证书，可以直接覆盖安装）。

## 修了什么（这一版的重点）

0.9.2 在手机上首启要先把官方游戏文件取下来、再用 Java 编译成它能读的形式。这两步在国内网络下都会断：

1. **取官方文件**：原来直连 `piston-meta.mojang.com` 和 `resources.download.minecraft.net`，手机在国内经常连不上，界面就停在"无法使用官方源"。现在 Android 构建改走 BMCLAPI 镜像（`bmclapi2.bangbang93.com`），每个文件仍按版本文件里的 sha1 校验；镜像拿不到或哈希不对，立刻回退到 Mojang 官方地址重取，不会卡死。
2. **Java 运行时**：首启要下 38 MB 的 OpenJDK 25 for Android（GitHub Release），这一步也常失败。现在这个运行时直接打进 APK 的 `assets/jre25-android-arm64.tar.xz`，首启只解包不下载；大小和 sha256 都校验，坏包会自己回退成下载。

改动只涉及取源与运行时安装（`crates/starling-account/src/files.rs`、`java.rs`、`crates/sunrise-client/src/preparer.rs`、`packaging/android/build_apk.py`），游戏逻辑、账户、联机一行没动。

## 汉化

三份补丁（来自 starling-modlib）：

- `hanhua-091.patch`：语言包 `zh_cn.json`，Starling 334 条 + Sunrise 578 条
- `hanhua-ui-092.patch`：游戏内 Starling 控制中心（`android_control_ui.rs`）+ 启动器页面（`launcher_pages.rs`）里写死的英文字面量
- `hanhua-launcher-092.patch`：21 个启动器文件（账号、目录、浏览器、详情页、文档、显示设置、皮肤工作室等）

## 字体

0.9.2 主题字体是 `crates/sunrise-theme/fonts` 下四款 Geist（Regular / Medium / SemiBold / Mono），只有拉丁字形，中文会画成 □。本包把这四款换成 Noto Sans SC 子集（GB2312 常用字 + 三份 `zh_cn.json` 里出现的字 + 拉丁），代码没改——字体是 `include_bytes` 编进 `.so` 的。

- 许可：SIL Open Font License 1.1，随包带 `OFL-NotoSansSC.txt`
- Bricolage Grotesque、Pixelify Sans 没动：只有 sunrise-server（网页面板、Discord）会读，APK 里不带

## 和 v0.9.2-zh-r1 的区别

- 修了官方源：Android 走 BMCLAPI 镜像，失败回退 Mojang，sha1 校验不变
- 修了 Java 运行时：38 MB OpenJDK 25 内置进 APK，首启不再从 GitHub 下载
- 汉化与字体与 r1 相同（三个补丁 + Noto Sans SC 四款）
- 包体从 112.7 MB 涨到 143.8 MB，多出来的就是内置运行时

## 正版登录

0.9.2 走 `login.microsoftonline.com/consumers` 的 device code 流程（`CLIENT_ID f2719b6f-5617-4631-b2d7-a21defa191fc`，scope `XboxLive.signin` + `offline_access`），本包没动这块。流程：登录页出 9 位码 → 手机或电脑开 `aka.ms/linkphone` 输码 → 同意授权 → 回启动器等它换 Xbox token 并校验游戏所有权。

## 联机

本包不含联机补丁（`login-friends.patch` 未接），联机、邀请码相关行为跟上游默认一致。

## 注意

- 只编了 arm64-v8a，32 位设备装不上
- 与官方 Starling 同包名，二选一；和之前汉化包同签名，可直接覆盖升级，存档在游戏目录里不受影响
- 包里不带任何第三方 mod，mod 自己放进 `horizon-mods`
- 镜像只换下载地址，文件仍逐一按 Mojang 的 sha1 校验；版本文件与客户端 jar 的哈希也仍按 Starling 的 pin 校验，版本不对会明确报错而不是装错
- 只汉化界面文案与语言包，没改内核玩法

## 安装

下载 APK → 允许未知来源安装 → 装完首次启动，让它把游戏文件准备好（这一步现在走镜像，国内网络能过）。已经装了旧汉化包的，直接覆盖安装。

## 校验值

- 大小：150,797,120 字节（143.81 MB）
- md5：`e085f4c823ac20cbc5d14181f9ed9833`
- sha256：`403d22ee72cc6b603b72be2dac4ae309c5b37e2cc391806f97200972ab8c62f0`

构建记录：`build-zh-092` run 49327285476（仓库 Sage4483/starling-modlib），提交 `a3e5f05`，约 15 分钟。构建里核过：APK 的 `assets/jre25-android-arm64.tar.xz` 是 38,031,580 字节、`prepare-kit.zip` 里 77 个 exporter 类齐全、镜像地址与中文串都在库里。