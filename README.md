# 项目规则讲解视频（rule-explainer-video）

把一张活动项目的规则页丢给 WorkBuddy，就能得到一条带配音和字幕的玩法示意动画，横屏、竖屏一次出齐，还能边聊边改。

![火锅英雄示意动画](examples/火锅英雄/示例.gif)

- 作者：vagniertrapeni518-maker
- 版本：1.1.0
- 许可：自有代码 MIT

## 效果示例

输入是一张项目规则页：

<img src="examples/火锅英雄/项目页.png" width="360" alt="火锅英雄项目页">

输出是按规则一步步演示的示意动画：

<table>
<tr>
<td><img src="examples/火锅英雄/横屏_开场.png" width="420" alt="片头"></td>
<td><img src="examples/火锅英雄/横屏_过程.png" width="420" alt="过程"></td>
</tr>
<tr>
<td><img src="examples/火锅英雄/横屏_片尾.png" width="420" alt="片尾"></td>
<td align="center"><img src="examples/火锅英雄/竖屏_过程.png" width="180" alt="竖屏"></td>
</tr>
</table>

完整成片（48 秒）：[横屏 1920×1080](examples/火锅英雄/横屏.mp4) · [竖屏 1080×1920](examples/火锅英雄/竖屏.mp4) · [分镜](examples/火锅英雄/分镜.json) · [字幕](examples/火锅英雄/字幕.srt)

画面是按规则数据画出来的示意动画，适合运动会、团建、家庭日等需要快速讲清玩法的场景，例如方案展示、现场大屏讲解、提前发到群里或培训执行人员。

## 适用环境

| 项目 | 要求 |
| --- | --- |
| 系统 | Windows 10 / Windows 11（64 位） |
| 对话助手 | WorkBuddy（已在 5.13.2 上使用过），选择能看图的模型 |
| 浏览器 | Microsoft Edge（没有时会尝试 Chrome） |
| 其他 | 不用另装 Python 或 FFmpeg，完整安装包已自带；不用申请 API Key |

## 安装（三步）

1. **下载。** 打开 [Releases](https://github.com/vagniertrapeni518-maker/rule-explainer-video/releases/latest)，下载 `rule-explainer-video-1.1.0-windows.zip`。不要用 Code 按钮里的「Download ZIP」，那个只是源码，没有运行环境。国内无法访问 GitHub 时可向发布人索取安装包。
2. **放到位。** 解压后，把里面的 `rule-explainer-video` 文件夹整个放进 `%USERPROFILE%\.workbuddy\skills`（没有 skills 文件夹就新建一个）。放好后层级是这样，不要多套一层：

   ```text
   %USERPROFILE%\.workbuddy\skills\rule-explainer-video\
   ├─ SKILL.md
   ├─ render.bat
   ├─ scripts\
   ├─ runtime\
   ├─ references\
   └─ assets\
   ```

3. **重启 WorkBuddy。** 完全退出 WorkBuddy（右下角托盘里的图标也要退出），再重新打开。

想先确认环境，可以双击文件夹里的 `render.bat`，看到「自检通过：渲染环境可用。」就行。

## 使用

在 WorkBuddy 里新建一个任务，把项目规则页图片拖进去，说：

> 用项目规则讲解视频技能，把这张项目规则页做成讲解视频。

弹出执行命令的确认框时，确认是这个技能的 `render.bat` 后点允许。也可以这样说：

- 「把这段规则做成讲解视频：……」
- 「只要竖屏，把这张项目页做成玩法演示。」
- 「这一页有好几个项目，只做火锅英雄。」

成片保存在当前工作空间的 `规则视频\项目名\成片\v1`，WorkBuddy 会在回复里给出完整路径。每个版本文件夹里有视频、字幕、分镜和关键帧。

## 改稿

在同一个任务里直接说要改哪里：

- 「第三步慢一点」
- 「只要竖屏」 / 「只要横屏」
- 「旁白口语一点」
- 「用本地配音」 / 「用在线配音」
- 「换个男声」
- 「关掉背景音乐」 / 「音乐小一点」
- 「圆盘放中间」
- 「人物再大一点」
- 「先给我看看效果」

每次改稿会另存为 `成片\v2`、`成片\v3`……，旧版本保留不动。

## 配音说明

- **默认在线配音**：通过开源库 edge-tts 调用微软 Edge 的在线朗读服务，**旁白文字会发送给微软**。
- 连不上在线服务时，会自动改用 Windows 自带的本地语音；恢复联网后再出片会换回在线配音。
- **只用本地配音**：对 WorkBuddy 说「用本地配音」；或把 `assets/settings.json` 里的 `tts_default` 改成 `local`，之后默认都不联网配音。
- 预览图不配音、不联网。
- edge-tts 是第三方工具，使用的不是微软正式提供的开发接口。在线配音能否用于企业或商业成片，目前未确认，请按所在单位的规定决定，必要时改用本地配音。

画面绘制和视频合成都在本机完成。WorkBuddy 看图和对话时如何处理数据，由 WorkBuddy 自身的规则决定。

## 常见问题

**重启后 WorkBuddy 说找不到这个技能？**
打开 `%USERPROFILE%\.workbuddy\skills\rule-explainer-video`，看里面是不是直接有 `SKILL.md`。最常见的问题是多套了一层文件夹，或者直接把压缩包放了进去。同时确认 WorkBuddy 是完全退出后再打开的。

**它没有看图，或者看不懂图片？**
换一个能看图的模型，或者把规则文字直接发给它。

**为什么会弹出执行命令的确认？**
技能要在本机运行 `render.bat` 来画动画、合成视频。确认路径是本技能目录里的 `render.bat` 后再允许。

**提示找不到 Edge 或浏览器没有响应？**
先确认 Microsoft Edge 能正常打开，再双击 `render.bat` 自检。

**提示缺少 runtime 或 ffmpeg？**
多半是没有解压完整，或者用的是源码包。重新下载 Release 里的 `rule-explainer-video-1.1.0-windows.zip` 并完整解压。如果文件被安全软件拦下，请联系所在单位的 IT 或维护人，不要直接关闭防护。

**声音变成了比较生硬的系统语音？**
这是在线配音暂时连不上，已自动换成电脑自带语音。联网后重新出一版即可；也可以说「重新生成配音」。

**动作和实际玩法不一样？**
直接告诉它哪里不对，比如「不是钻进去，是双手提着提手走」，它会改好后出新版本。

**怎样更新或卸载？**
更新前先移走旧的 `rule-explainer-video` 文件夹，再放入新的。卸载时删掉这个文件夹即可。

## 它怎么工作

1. WorkBuddy 的模型读规则页，按 [references/schema.md](references/schema.md) 写出 `分镜.json`。
2. `render.bat` 调用 Python 渲染器：校验分镜、合成配音、排时间轴。
3. 用本机 Edge 按时间轴画出画面，再用 FFmpeg 合成 mp4。

动作由接力、搬运、投掷、绕桩、整队前进、原地配合等积木拼成，不依赖某一个具体项目。

## 从源码运行

仓库里不含 Python、FFmpeg 等二进制。

**方式一：下载完整包。** 从 [Releases](https://github.com/vagniertrapeni518-maker/rule-explainer-video/releases) 下载 `rule-explainer-video-1.1.0-windows.zip` 后按上面的安装步骤使用。

**方式二：自行获取运行环境。** 需要本机有 Python 3.10 以上：

```bat
git clone https://github.com/vagniertrapeni518-maker/rule-explainer-video.git "%USERPROFILE%\.workbuddy\skills\rule-explainer-video"
cd /d "%USERPROFILE%\.workbuddy\skills\rule-explainer-video"
python tools/fetch_runtime.py
render.bat
```

`tools/fetch_runtime.py` 会从 python.org 和 PyPI 下载嵌入版 Python、依赖库和 FFmpeg，按 `tools/runtime.lock.json` 逐个校验 SHA-256，再组装成 `runtime/`。

也可以不开 WorkBuddy，直接渲染一份分镜：

```bat
mkdir "%USERPROFILE%\Desktop\视频工作空间\规则视频\火锅英雄"
copy examples\火锅英雄\分镜.json "%USERPROFILE%\Desktop\视频工作空间\规则视频\火锅英雄\"
copy examples\火锅英雄\项目页.png "%USERPROFILE%\Desktop\视频工作空间\规则视频\火锅英雄\"
set "WS=%USERPROFILE%\Desktop\视频工作空间"
render.bat "%WS%\规则视频\火锅英雄\分镜.json" "%WS%\规则视频\火锅英雄\成片" --workspace "%WS%"
```

分镜必须放在 `工作空间\规则视频\项目名\分镜.json`，输出目录固定是它旁边的 `成片`。

| 参数 | 作用 |
| --- | --- |
| `--check` | 只校验分镜 |
| `--preview` | 只出预览图，不配音 |
| `--only h` / `--only v` | 只出横屏或竖屏 |
| `--tts online` / `--tts local` | 指定配音方式 |
| `--refresh-voice` | 重新获取在线配音 |
| `--selftest [目录]` | 自检渲染环境 |

另有一个默认不用的[备用 API 模式](references/api-mode.md)。

### 目录

| 路径 | 内容 |
| --- | --- |
| `SKILL.md` | 给 WorkBuddy 的技能说明 |
| `render.bat` | Windows 启动入口 |
| `scripts/` | 校验、时间轴、画面、配音代码 |
| `references/` | 分镜格式说明 |
| `assets/` | 示例分镜、默认设置 |
| `examples/` | 示例素材与成片 |
| `tools/` | 获取运行环境、打包 Release 的脚本 |
| `LICENSES/` | 第三方许可证文本 |

## 已知限制

- 只表现玩法的大致过程，不会还原每一个细节。
- 一条视频只有一个共用的计数器和计时器，多队各自排名只能简化表现。
- 目前只支持 Windows。

## 第三方组件与许可

本项目自有代码采用 [MIT 许可](LICENSE)，Copyright (c) 2026 vagniertrapeni518-maker。

完整安装包包含以下第三方组件，它们各自遵循原有许可：

| 组件 | 许可 |
| --- | --- |
| Python 3.12.10 嵌入版 | PSF-2.0 |
| FFmpeg 9.0.2（gyan.dev essentials 构建，含 x264） | GPL-3.0-or-later |
| edge-tts 7.4.3 | LGPL-3.0（srt.py 为 MIT） |
| Pillow 等其他 Python 库 | 见安装包内 `runtime/licenses` |

### FFmpeg 说明

完整安装包附带的是 gyan.dev 9.0.2-essentials 构建的 FFmpeg（GPL v3，含 libx264）。Release 中已一并提供 FFmpeg 9.0.2 源码及签名、构建信息。该构建方没有公开完整的构建脚本，部分依赖库（如 xvid、cairo、libiconv）的源码版本无法逐一对应。如需对应源码，可以开 issue 联系。后续版本计划改用公开构建脚本的 FFmpeg 构建。

详细来源和 SHA-256 见 [第三方组件与来源说明.md](第三方组件与来源说明.md)。本项目只把 FFmpeg 作为独立程序调用。Release 地址：[v1.1.0](https://github.com/vagniertrapeni518-maker/rule-explainer-video/releases/tag/v1.1.0)。

背景音乐由 `scripts/audio.py` 现场合成，没有使用外部音乐素材。示例中的照片和规则页仅用于演示本工具的效果，不包含在 MIT 许可范围内。

## 免责声明

- 本软件按「现状」提供，不作任何明示或暗示的保证。
- 分镜由 AI 模型生成，可能出现理解偏差。正式对外使用前，请对照原始规则检查成片。
- 使用他人的图片、规则或客户资料制作和发布视频前，请确认自己有相应权利。
- 本项目是独立的第三方技能，与 WorkBuddy、Microsoft、FFmpeg 项目没有隶属关系。相关名称和商标归各自权利人所有。
- 使用在线配音时，请自行判断是否符合所在单位规定和服务条款。
