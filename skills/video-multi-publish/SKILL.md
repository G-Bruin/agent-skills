---
name: video-multi-publish
description: >-
  For any local video file across any project, generate platform-tailored copy
  for Xiaohongshu (小红书), WeChat Channels (微信视频号), and Douyin (抖音),
  present the drafts for mandatory human review, and publish via local Social
  Auto Upload (SAU) only after explicit user approval. Use when the user asks to
  prepare copy and publish a finished video to multiple platforms. Do not use
  for pure scriptwriting, video rendering, or code changes.
---

# Video Multi-Publish

Generate differentiated copy for a finished local video, pause for explicit human review, then publish through a local [Social Auto Upload](https://github.com/dreammis/social-auto-upload) installation.

Reference specs: [platforms.md](references/platforms.md). Helper CLI: [publish.py](scripts/publish.py).

## Workflow

### 1. Inspect Video and SAU Environment

Run the read-only status check (pass `--sau-dir` or set `SAU_HOME` if SAU is not in a default location; pass `--account` or set `SAU_ACCOUNT` if multiple accounts exist):

```text
python scripts/publish.py status --video "<path/to/video.mp4>" [--cover "<path/to/cover.png>"] [--sau-dir "<SAU_HOME>"] [--account "<account>"]
```

- Check `ready` (`true` requires `sau_cli.py` and `.venv` Python). If `false`, ask the user to install or point `SAU_HOME` to their SAU directory and stop.
- Check `saved` (`douyin`, `tencent`, `xiaohongshu`).
  - If the user asked for "2 platforms" without specifying which ones, pick 2 platforms that already have `saved: true` (for example `tencent` and `xiaohongshu`) and clearly note that choice in the review sheet.
  - If a requested platform has `saved: false`, inform the user. Only after they agree, run:
    ```text
    python scripts/publish.py login --platform <platform> [--sau-dir "<SAU_HOME>"] [--account "<account>"]
    ```
    Wait for the user to finish scanning the QR code in the opened Chromium window.
- If no cover image is provided, ask whether to proceed without one or extract a clean frame using `ffmpeg` (save next to the task's temp dir, never overwrite source media).

### 2. Draft Platform-Tailored Copy

Read [platforms.md](references/platforms.md) and write **distinct** copy for each target platform based on the video's actual topic, script, or context (never paste identical text everywhere):

- **`xiaohongshu` (小红书)**: title `<= 20` chars, atmospheric and save-worthy description, 3–6 focused tags.
- **`douyin` (抖音)**: title `<= 30` chars, strong opening hook or relatable punchline, short description with an optional light question, 3–5 tags.
- **`tencent` (微信视频号)**: title `<= 150` chars (recommended `12–28` chars), restrained tone suitable for WeChat sharing, 3–5 tags.

Verify rules before displaying:
- At most `10` tags per platform, each `<= 40` chars, no `,`, `#`, or control characters.
- No `{`, `}`, `\`, or control characters in title/description (`description <= 1000` chars).
- If the video uses AI-generated voiceover or visuals, include a clear disclosure note (e.g. `配音由 AI 合成`) in every description.

### 3. Mandatory Human Review Gate (NEVER Skip)

Present a concise Markdown review sheet containing:
- Video file path, cover path (or "none"), resolution/duration (from `probe`), and AI disclosure status.
- Account name and target platforms with current login status (`saved`).
- For each platform: title (with exact character count), full description, and tag list.

**STOP and wait for the user's explicit approval** (e.g. "OK", "确认发布", "发吧") or revision requests. If revisions are requested, update and show the review sheet again. **Never** run `publish` before explicit approval.

### 4. Publish and Report

After explicit approval, write one UTF-8 temp JSON spec per approved platform:

```json
{
  "platform": "xiaohongshu",
  "video": "/abs/path/to/video.mp4",
  "cover": "/abs/path/to/cover.png",
  "title": "不超过20字的标题",
  "description": "正文内容",
  "tags": ["标签1", "标签2"]
}
```

Run for each approved platform (sequentially or in parallel across different platforms; do not run two uploads to the same platform concurrently):

```text
python scripts/publish.py publish --spec "<temp_spec.json>" --confirmed [--sau-dir "<SAU_HOME>"] [--account "<account>"]
```

Remove the temporary spec JSON files after execution.

- If the browser shows a CAPTCHA, slider, SMS check, or secondary verification, tell the user to complete it manually in the opened Chromium window. Never attempt to bypass anti-bot checks.
- Report a final summary table (`platform` / `status` / `message`):
  - `submitted`: tool exited cleanly; final review/visibility must be checked on the platform backend.
  - `auth_failed`: login check failed before uploading; safe to log in again and retry.
  - `unknown`: upload started or errored before confirming completion; ask the user to check the platform dashboard before retrying to avoid duplicate posts.

## Security Rules

- Never read, print, copy, or commit `cookies/*.json` or credentials.
- Never invoke `upload-video` without explicit user confirmation and `--confirmed`.
- Never use shell string interpolation for titles, descriptions, or tags; always pass them through `--spec <json>`.
