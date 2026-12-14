## 这个包是什么

Starling 0.9.2 的纯汉化包，r3：**修好了模组编译源**（官方的 build 源用不了的那个问题）。上游 `v0.9.2` 源码 + 三份汉化补丁 + 取源/运行时补丁 + 编译源补丁 + 四款中文字体。没塞任何模组，没改内核玩法。

包名 `io.github.juanluci.starling`，versionName `0.9.2`，versionCode `16`，minSdk 26，签名 `CN=Starling ZH`（和之前几个汉化包同一张证书，可直接覆盖安装）。

## 修了什么（这一版的重点）

**官方编译源用不了，根因是包没报自己的 build。**

Starling 的模组编译（Compile v2）不在手机本地编译：它按游戏库的提交号去官方 store（`starling-client/mod-builds`）取 `mods-<build>/index.json`，直接用那边编译好的模组库，没有的才请服务现编。而之前的纯汉化包是从导出的源码 tarball 编的，`build_apk.py` 里 `git rev-parse HEAD` 取不到提交，游戏库的 build 就成了 `local`；store 里没有 `mods-local`，于是界面报：

> This Starling doesn't say its build, so the mod store can't serve it.

——也就是你说的"官方编译源无法使用"，确实是 built/版本的问题。

这一版做了两件事：

1. 打上 modlib 的 `mods-built-091.patch`：`build_apk.py` 改 `env.setdefault`，外部传进来的提交号不会被它自己覆盖，导出源码树也能留住身份。
2. 构建时指定 0.9.2 的提交号 `4dd63858a1eba1ab8d52d0f5d8912eeff2ea14ef`（`SUNRISE_ANDROID_BUILD_COMMIT` / `SUNRISE_GAME_BUILD_ID`），`libsunrise_mod_host.so` 与游戏库都报这个 build。

结果是这个包和官方 0.9.2 同一个 build：store 里那一版已备好 **147 个模组库**（外加 70 条标记为编不过的），装模组后 Compile 直接下载现成库，不再需要现场编译，也不会被"这个 build 没有库"挡回来。

## 之前两版的修正还在

- **官方游戏文件**：走 BMCLAPI 镜像，每个文件仍按 Mojang 的 sha1 校验，失败自动回退官方地址
- **Java 运行时**：38 MB OpenJDK 25 for Android 打进 `assets/jre25-android-arm64.tar.xz`，首启只解包不下载

## 汉化

三份补丁：`hanhua-091.patch`（语言包 zh_cn.json，Starling 334 条 + Sunrise 578 条）、`hanhua-ui-092.patch`（游戏内控制中心与启动器页面写死的英文）、`hanhua-launcher-092.patch`（21 个启动器文件）。

## 字体

`crates/sunrise-theme/fonts` 下四款 Geist（Regular / Medium / SemiBold / Mono）换成 Noto Sans SC 子集（GB2312 常用字 + 语言包里出现的字），中文不再出方块或缺字。许可 SIL OFL 1.1，随包带 `OFL-NotoSansSC.txt`。

## 和 v0.9.2-zh-r2 的区别

- 报出 0.9.2 的 build（`4dd63858…`），官方编译源的 147 个模组库可直接用
- 其余（镜像取源、内置 JRE、汉化、字体）与 r2 相同
- 大小 150,817,600 字节，与 r2 基本相同

## 正版登录

走 `login.microsoftonline.com/consumers` 的 device code 流程，未改动。登录页出 9 位码 → 手机或电脑开 `aka.ms/linkphone` 输码 → 同意授权 → 回启动器等它换 Xbox token 并校验游戏所有权。

## 联机

不含联机补丁，行为与上游默认一致。

## 注意

- 只编了 arm64-v8a
- 与官方 Starling 同包名，二选一；与之前汉化包同签名，可覆盖升级，存档不受影响
- 包里不带任何第三方 mod，mod 自己放进 `horizon-mods`
- 镜像只换下载地址，文件仍按 Mojang 的 sha1 校验
- 只汉化界面文案与语言包，没改内核玩法

## 安装

下载 APK → 允许未知来源安装 → 首次启动让它把游戏文件准备好。装过旧汉化包的直接覆盖。

## 校验值

- 大小：150,817,600 字节（143.83 MB）
- md5：`66ca905af7d58a8f891a6864e89a2bd8`
- sha256：`eb727eea04f8136675ba19f47cecaa34b35a2597433eca89d1d8aa73858d0c28`

构建记录：`build-zh-092` run 49342685935（Sage4483/starling-modlib），提交 `0a857b8` 之后一版。构建内核过：`libsunrise_mod_host.so` 里 `4dd63858…` 出现 8 次、JRE 38,031,580 字节、77 个 exporter 类齐全、镜像地址与中文串都在。