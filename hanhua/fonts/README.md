# 汉化字体（中文字形）

`crates/sunrise-theme/fonts/` 里的四款 Geist 只有拉丁字形，界面出现 □。构建时用这里的
Noto Sans SC 子集覆盖它们，代码不用改：

- NotoSansSC-Regular.otf → Geist-Regular.ttf、Geist-Medium.ttf、GeistMono-Regular.ttf
- NotoSansSC-Bold.otf    → Geist-SemiBold.ttf

子集范围：GB2312 常用字 + 三份 zh_cn.json 里出现的字 + 拉丁。
许可：SIL Open Font License 1.1，见 OFL-NotoSansCJK.txt。
