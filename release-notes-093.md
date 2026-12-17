## 这个包是什么

Starling 0.9.3 的纯汉化包。上游 `v0.9.3` 源码 + 四份汉化补丁 + 取源/运行时补丁 + 编译源补丁 + 四款中文字体。没塞任何模组，没改玩法逻辑。

包名 `io.github.juanluci.starling`，versionName `0.9.3`，versionCode `17`，minSdk 26，签名 `CN=Starling ZH`（和之前几个汉化包同一张证书，可直接覆盖安装）。

## 编译源（官方源可用）

包报的是 0.9.3 自己的提交号 `e8f7d1528fd3384287110e52b62f770e0bae0df6`，与官方同 build，没有改 build 身份。store 里这一版已有 **302 个模组库**（另有 405 条标记为编不过），Compile 直接用现成库下载，不需要现场编译。

做法只是让导出的源码树别丢身份：打上 modlib 的 `mods-built-091.patch`（`build_apk.py` 用 `env.setdefault`，不会覆盖外部传入的提交号），构建时把 0.9.3 的真实提交号传进去。游戏逻辑、联网、编译流程一行没动。

## 汉化

- `hanhua-091.patch`：语言包 `zh_cn.json`，Starling 334 条 + Sunrise 578 条
- `hanhua-ui-093.patch`：游戏内 Starling 控制中心（`android_control_ui.rs`）+ 启动器页面（`launcher_pages.rs`）里写死的英文，按 0.9.3 源码重新生成
- `hanhua-launcher-092.patch`：21 个启动器文件（账号、目录、浏览器、详情页、文档、显示设置、皮肤工作室等）
- `hanhua-text-093.patch`：0.9.3 新增的三条提示——按钮上限提示、原生模组自动更新提示、准备游戏文件的状态行

## 字体

`crates/sunrise-theme/fonts` 下四款 Geist（Regular / Medium / SemiBold / Mono）换成 Noto Sans SC 子集（GB2312 常用字 + 语言包里出现的字），中文不出方块、不缺字。许可 SIL OFL 1.1，随包带 `OFL-NotoSansSC.txt`。

## 顺手保留的两处修正

- **官方游戏文件**：走 BMCLAPI 镜像，每个文件仍按 Mojang 的 sha1 校验，失败自动回退官方地址
- **Java 运行时**：38 MB OpenJDK 25 for Android 打进 `assets/jre25-android-arm64.tar.xz`，首启只解包不下载

## 与 0.9.2 汉化版的关系

0.9.3 上游改动不大：重写了启动器里 Vulkan/OpenGL 的选择（选了 Vulkan 就真走 Vulkan，不再悄悄退回 OpenGL ES）、修了 UI 文字图集用完后的重排（长描述滚动时文字和截图串位）、原生模组跟随注册表自动更新、触控布局导出条的导入修正、鼠标右键在指针捕获下的识别。这些都在本包里。

## 注意

- 只编了 arm64-v8a，32 位设备装不上
- 与官方 Starling 同包名，二选一；与之前汉化包同签名，可覆盖升级，存档在游戏目录里不受影响
- 包里不带任何第三方 mod，mod 自己放进 `horizon-mods`
- 镜像只换下载地址，文件仍按 Mojang 的 sha1 校验
- 只汉化界面文案与语言包，没改内核玩法

## 安装

下载 APK → 允许未知来源安装 → 首次启动让它把游戏文件准备好（现在走镜像，国内网络能过）。装过旧汉化包的直接覆盖。

## 校验值

- 大小：150,825,792 字节（143.84 MB）
- md5：`84b23603f4e052be45943a376c2369fa`
- sha256：`d82f4e18e862c467b9d7dc062ac90d896a125a7a78c9808981d1ddd550e0af18`

构建记录：`build-zh-093` run 49997337510（Sage4483/starling-modlib），提交 `45a6e11`。构建内核过：`libsunrise_mod_host.so` 里 `e8f7d152…` 出现 8 次、JRE 38,031,580 字节、77 个 exporter 类齐全、镜像地址与中文串都在。