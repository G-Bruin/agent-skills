# agent-skills

一套面向 **Codex** 和 **Gemini / Antigravity** 通用的开源 Agent Skills 集合。每个技能采用标准 `SKILL.md` 结构，配套 `agents/openai.yaml` 与纯标准库脚本，跨项目、零耦合、开箱即用。

## 已收录技能

| 技能 | 说明 | 依赖 |
|---|---|---|
| [`video-multi-publish`](skills/video-multi-publish/SKILL.md) | 为任意本地视频定制多平台（小红书 / 微信视频号 / 抖音）差异化发布文案，经人工审核确认后通过本机 [Social Auto Upload](https://github.com/dreammis/social-auto-upload) 自动分发 | Python 3.10+、本地 SAU 环境（可选 `ffprobe`） |

## 快速安装

### Windows (PowerShell)

```powershell
# 同时安装到 Codex (~/.codex/skills) 和 Gemini/Antigravity (~/.gemini/config/skills)
.\install.ps1 -Target all -Force

# 仅安装指定技能或指定客户端
.\install.ps1 -Target codex -Skill video-multi-publish -Force
.\install.ps1 -Target gemini -Skill video-multi-publish -Force
```

### macOS / Linux

```bash
chmod +x install.sh
./install.sh --target all --force
# 或：./install.sh --target codex --skill video-multi-publish --force
```

## 环境配置（`video-multi-publish`）

本技能不绑定任何项目目录或账号名，通过以下环境变量（或 CLI 参数）定位本机 SAU：

- `SAU_HOME`：Social Auto Upload 安装目录（包含 `sau_cli.py` 与 `.venv`）。未设置时自动按 `./data/sau`、`~/social-auto-upload`、`~/sau` 顺序查找。
- `SAU_ACCOUNT`：使用的 SAU 账号名。未设置时会自动检测 `cookies/` 下已有的账号。

PowerShell 示例：

```powershell
$env:SAU_HOME = "D:\path\to\social-auto-upload"
$env:SAU_ACCOUNT = "default"
```

Bash / Zsh 示例：

```bash
export SAU_HOME="$HOME/social-auto-upload"
export SAU_ACCOUNT="default"
```

## 使用方式

- **Codex**：
  `$video-multi-publish 为 D:\videos\demo.mp4 准备小红书和微信视频号两套发布文案，等我确认后自动发布。`
- **Gemini / Antigravity**：
  直接自然语言说明视频路径与目标平台，例如：“帮我用 video-multi-publish 给这个视频准备两个平台的文案，我审核 OK 后发布”。

## 安全与约束

- `publish.py` 仅使用 Python 标准库，通过参数数组调用 `sau_cli.py`，禁止 `shell=True` 拼接命令，并剥离无关环境变量避免泄露 API Key。
- 严格禁止在未经用户明确确认的情况下发布（CLI 强制要求 `--confirmed`）。
- 仅检查 `cookies/<platform>_<account>.json` 文件名与非空状态，**从不读取、打印或上传 Cookie 内容**。
- 遇到验证码、滑块或二次验证时停止等待用户在浏览器中手动完成，不提供绕过机制。

## 运行测试

```powershell
python -m unittest discover -s skills/video-multi-publish/scripts -v
```

## License

[MIT](LICENSE)
