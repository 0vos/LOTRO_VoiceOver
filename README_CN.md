# LOTRO VoiceOver —《指环王 Online》全游戏离线语音包插件

[English README](./README.md)

面向《指环王 Online》（LOTRO）的 **100% 离线** NPC 头顶 `/say` 语音插件，共收录 **49,596 条**配音：

- **覆盖范围**：全部 **717 个 `Instance:` 副本** + 史诗主线 `Interlude / Prologue / Book / Chapter` 大世界剧情 + `Mission` + `Raid` + `Skirmish` + 节日副本（如 *Yule: The Battle at Frostbluff*）+ 野外 NPC 对话。
- **纯离线零依赖**：无需联网、无需在玩家电脑上解包 `.dat`；Windows 端采用原生 `winmm.dll`（带 MediaPlayer 兜底）零延迟播放，**无需安装 `ffmpeg`/`ffplay`**。
- **双通道捕获**：同时支持官方 Lua 插件桥接（`VoiceOver`）与游戏自带 `/chatlog on` 实时句柄监听，不丢句。
- **双层官方配音防撞车**：
  - **第一层**：内置 2,823 条已知官方配音黑名单 + 游戏内 `/vo blacklist`（或悬浮条 `HasVO` 按钮）一键学习拉黑。
  - **第二层（可选）**：系统音频回环实时人声检测（Windows `pyaudiowpatch` / macOS BlackHole + `sounddevice`）。
- **无损音量统一**：全部 49,694 条 CBR 32kbps 单声道 MP3 均已通过 `mp3gain` 无损拉齐至 `92.0 dB`（约 `-16 LUFS`）。

## 目录结构

```text
LOTRO_VoiceOver/
├── Plugins/LotroVO/
│   ├── VoiceOver.plugin              # LOTRO Lua 插件描述文件
│   └── VoiceOver/Main.lua            # 官方 Turbine Lua 插件与悬浮控制条
├── companion/
│   ├── lotro_vo_bridge.py          # 跨平台双通道语音伴侣
│   └── official_vo_blacklist.json     # 2,823 条官方原声黑名单
├── voice_pack/
│   ├── VOICE_PACK_INDEX.json          # 49,596 条台词 -> 音频索引
│   └── (*.mp3 请从 Releases 下载解压至此)
├── 0_Build_Portable_Runtime.bat       # 可选：一键下载便携版 Python 3.12（支持 AMD64/ARM64）
├── 1_Install_Plugin.bat               # 一键安装 Lua 插件 + 注册静默开机自启 + 后台启动
├── 2_Start_VoiceOver.bat              # 前台黑框运行模式（实时查看 [PLAY]/[MISS] 日志）
├── 3_Disable_AutoStart.bat            # 取消开机自启
└── 4_Test_Audio.bat                   # 不开游戏直接测试音频播放
```

## 快速安装（Windows）

1. **下载离线语音包**
   - 从本仓库 **Releases** 页面下载 `voice_pack.zip`（约 950 MB，含 49,694 个 `.mp3`），将全部 `.mp3` 解压到 `LOTRO_VoiceOver\voice_pack\` 目录。
   - 把整个 `LOTRO_VoiceOver` 文件夹放到固定盘符目录（例如 `D:\LOTRO_VoiceOver\`，不要放桌面）。
2. **准备运行环境（若本机未装 Python 3）**
   - 双击 `0_Build_Portable_Runtime.bat`，自动下载约 10 MB 的官方便携版 Python 3.12 到 `.\runtime\python\`。
3. **一键安装并启动（只需做一次）**
   - 双击 `1_Install_Plugin.bat`：自动复制 Lua 插件到 `Documents\The Lord of the Rings Online\Plugins\LotroVO\`、注册 Windows 静默开机自启并立刻在后台运行（无黑框、不抢全屏焦点）。
4. **游戏内启用**
   - 进入游戏 -> 打开 **Manage Plugins** -> 点击列表右上角绿色刷新按钮 -> 选中 `VoiceOver` -> 点击 **Load** -> 将右下角 `Automatically Load For` 设为 `All Characters`。
   - **建议同时在游戏聊天框输入 `/chatlog on`**，确保所有 NPC `/say` 台词全覆盖。
   - 聊天框输入 `/vo test` 听到测试语音即配置完成。

## 游戏内常用指令

| 指令 | 说明 |
| :--- | :--- |
| `/vo test` | 播放测试语音，验证音频通路 |
| `/vo on` / `/vo off` | 开启或暂停配音播放 |
| `/vo vol 80` | 调节播放音量（`0`–`100`） |
| `/vo stop` | 立刻停止当前正在播放的语音 |
| `/vo blacklist` | 停止并将上一句永久加入“官方已有配音”黑名单 |
| `/vo ui` | 显示 / 隐藏游戏内迷你悬浮控制条 |

## 排查与维护

- **查看日志**：后台静默日志在 `companion\lotro_vo.log`（启动首行应显示 `49596 clips ready`）；需要实时观察可双击 `2_Start_VoiceOver.bat`。
- **独立测音**：双击 `4_Test_Audio.bat` 可在不进游戏的情况下直接测试播放。
- **关闭自启**：随时双击 `3_Disable_AutoStart.bat` 即可清除注册表自启项。

## 声明

本项目为非官方粉丝向沉浸/辅助插件。*The Lord of the Rings Online* 相关商标与游戏文本归 Standing Stone Games 与 Middle-earth Enterprises 所有；本仓库插件与伴侣代码采用 MIT 协议开源。
