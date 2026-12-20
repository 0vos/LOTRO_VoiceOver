# LOTRO VoiceOver —《指环王 Online》全游戏离线语音插件

[English README](./README.md) · [GitHub 开源主页](https://github.com/0vos/LOTRO_VoiceOver)

为《指环王 Online》（LOTRO）提供 **100% 离线** NPC 头顶 `/say` 配音，共收录 **49,596 条**台词（覆盖全部 717 个 `Instance:` 副本、史诗主线 `Interlude / Prologue / Book / Chapter`、外传 `Mission`、团本 `Raid`、`Skirmish`、节日副本及大世界 NPC 对话），Windows 端免 `ffmpeg` 原生零延迟播放，内置双层官方原声防撞车机制，所有音频均已无损统一音量。

### 制作方式
- **语音合成模型**：基于 Bilibili 开源的 **IndexTTS-2.5**（支持情感与语速控制）离线批量合成。
- **声线与防撞车**：以游戏内 1,208 位官方已配音角色的参考声线做零样本音色克隆（未绑定角色按性别与种族回退至对应声线池），并结合 Whisper 转写筛出 2,823 条官方已有配音的黑名单以防重音撞车。
- **后期处理**：全部 49,694 条音频统一编码为轻量 CBR 32 kbps 单声道 MP3，并通过 `mp3gain` 无损拉齐响度至 `92.0 dB`（约 `-16 LUFS`）。

---

## 一、首次安装与启动（按顺序做完这 5 步）

### 第 1 步：先把语音文件放到 `voice_pack` 里（必须先做）
1. 将本仓库下载到本地，把整个 `LOTRO_VoiceOver` 文件夹放到固定位置（例如 `D:\LOTRO_VoiceOver\`，**不要放桌面或临时压缩包里直接运行**）。
2. 前往本仓库的 **Releases** 页面下载 `voice_pack.zip`（约 950 MB，含 49,694 个 `.mp3`）。
3. 将全部 `.mp3` 解压放进 `LOTRO_VoiceOver\voice_pack\`，确保它和 `VOICE_PACK_INDEX.json` 在**同一层目录**下：
   ```text
   LOTRO_VoiceOver\voice_pack\
   ├── VOICE_PACK_INDEX.json
   ├── 0000xxxx.mp3
   └── ...（共 49,694 个 .mp3，注意不要多套一层 voice_pack\voice_pack\）
   ```

### 第 2 步：双击 `0_Build_Portable_Runtime.bat`
- 自动检测你的 Windows 架构（同时支持普通 **AMD64/x64** 和 **ARM64**），下载约 10 MB 的官方便携版 Python 3.12 到 `runtime\python\`。
- 看到 `[DONE]` 后关闭窗口即可。

### 第 3 步：双击 `1_Install_Plugin.bat`
- 自动将游戏内 Lua 插件安装到 `Documents\The Lord of the Rings Online\Plugins\LotroVO\`。
- 自动配置 Windows 开机静默自启，并**立刻在后台静默启动**语音伴侣进程（无黑框、不抢全屏焦点）。

### 第 4 步：在游戏「选人界面」勾选加载插件
1. 打开 LOTRO，在**角色选择界面**点击 **Manage Plugins**（插件管理）。
2. 点击列表右上角的绿色刷新按钮，选中 **`VoiceOver`**。
3. 将右下角 **Automatically Load For** 勾选为 **`All Characters`**（所有角色自动加载）。

### 第 5 步：进入游戏后开启聊天日志
1. 进入游戏世界，在聊天框输入：
   ```text
   /chatlog on
   ```
2. *(可选验证)* 在聊天框输入 `/vo test`，听到测试语音即全部配置成功！

---

## 二、以后每次玩游戏怎么用？

- **不用再点任何 `.bat` 文件！**
- 后台的 Python 语音伴侣进程会一直静默常驻，**关机重启电脑也会自动跟着启动**，不受开关机影响。
- 你以后每次打开 LOTRO 进入游戏世界后，只需要在聊天框输入一句 **`/chatlog on`** 即可正常听全游戏配音。

---

## 三、聊天日志路径与清理说明

输入 `/chatlog on` 后，LOTRO 会在游戏文档目录自动生成聊天记录文件（例如 `General_20261217_1.txt`），路径为：
```text
C:\Users\<你的用户名>\Documents\The Lord of the Rings Online\
```
本插件**不会自动删除**你的任何聊天日志；如果玩久了觉得旧的 `.txt` 日志文件太多，可以随时打开上述文件夹手动删除以前的日期文件。

---

## 四、后台进程管理、重新安装与更新

- **重新安装 / 替换语音包 / 移动文件夹**：
  1. 按 `Ctrl + Shift + Esc` 打开 **任务管理器（Task Manager）**。
  2. 找到正在后台运行的 **`Python` / `pythonw.exe`** 进程，**右键 → 结束任务（End task）**。
  3. 替换好文件后，再重新双击 **`1_Install_Plugin.bat`** 启动即可。
- **取消开机自启**：随时双击 `3_Disable_AutoStart.bat` 即可清除 Windows 注册表自启项。
- **排查与测试**：
  - 不进游戏测声音：双击 `4_Test_Audio.bat`。
  - 看实时 `[PLAY]` / `[MISS]` 黑框日志：先结束后台 `pythonw.exe`，再双击 `2_Start_VoiceOver.bat`。
  - 查看后台静默日志：打开 `companion\lotro_vo.log`（首行正常应显示 `49596 clips ready`）。

---

## 五、游戏内常用指令

| 指令 | 作用 |
| :--- | :--- |
| `/chatlog on` | 开启游戏聊天日志（每次进游戏输入一次，确保全覆盖） |
| `/vo test` | 播放测试语音，验证声音是否正常 |
| `/vo on` / `/vo off` | 临时开启或暂停配音 |
| `/vo vol 80` | 调节配音音量（`0`–`100`） |
| `/vo stop` | 立刻打断当前正在播放的语音 |
| `/vo blacklist` | 停止并将上一句永久加入“官方已有配音”黑名单 |
| `/vo ui` | 显示 / 隐藏游戏内迷你悬浮控制条 |

## 已知限制

当前语音包收录了 **Update 50.4（2026 年 12 月）** 之前客户端内的 **49,596 条** NPC 头顶 `/say` 台词，以下几类未包含在内：
- **后续新版本内容**：Update 50.4 及之后新增的任务与节日副本（例如 2026 耶鲁节新增的 Falinda Gawkes 任务线）。
- **任务弹窗文本**：本插件专注于头顶 `/say` 实时对话，不朗读接/交任务窗口（已主动排除约 7,316 条 NPC 交互/声望弹窗文本与 2,913 条超长任务段落）。
- **单词感叹句**：约 1,771 条仅含 1 个单词的喊叫（如 `Argh!`、`Burn!`、`Charge!`）。
- **少量边角台词**：约 741 条零星旧副本补充句，以及部分不带引号的大世界路人（Townsperson）随机闲聊。
- **官方原声台词**：2,823 条官方已有配音的台词被主动跳过，避免重音撞车。

## 致谢

- [Mirarkitty/lotro_mesh_viewer](https://github.com/Mirarkitty/lotro_mesh_viewer) — 离线制作语音包阶段用于解析游戏 `.dat` 档案以提取台词文本与官方参考音色（本插件仓库本身不包含其代码）。
- **Bilibili IndexTTS-2.5** — 用于离线批量合成全游戏语音的开源语音模型。
- **Whisper** 与 `mp3gain` — 用于筛查官方原声防撞车黑名单及无损响度均衡。

## 声明

本项目为非官方粉丝向离线语音插件。*The Lord of the Rings Online* 相关商标与文本归 Standing Stone Games 与 Middle-earth Enterprises 所有；本仓库代码采用 MIT 协议开源。
