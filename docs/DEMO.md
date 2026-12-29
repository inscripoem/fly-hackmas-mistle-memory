# Mistle-Memory · Stop the Sleigh!

[播放 74 秒演示视频](../demo/mistle-memory-demo.mp4) · [查看改派面单封面](../demo/poster.png)

Nina 改想要自行车，原先许愿的树屋却已经装上雪橇。Santa 在 Pinecone 找到仍想要树屋的 Leo。确认改派后，针式打印机打出新面单。等 Santa 睡醒，Big Red Book 里还能找到两份礼物各自的去向。

## 演示流程

| 时间 | 操作与画面 | 核对内容 |
|---|---|---|
| 0–17 秒 | 从 HO HO HOLD IT! 弹窗切到主页和请求路线图。 | Santa agent 运行在 Fly.io Sprite 上，通过 Sprites 的 Pinecone connector 读写愿望。Pinecone API key 留在 Fly 组织，Sprite 内没有密钥。 |
| 17–29 秒 | 在 Tell Santa 点击第一个示例 `Nina wants a bicycle`，提交，选择 REPLACE OLD WISH。 | 旧愿望是树屋，来源显示 Pinecone retrieval。新愿望是自行车。 |
| 29–39 秒 | STOP THE SLEIGH! 提醒礼物已打包。放大 Leo 的原始愿望、日期和来源，点击 RE-ROUTE GIFT。 | Leo 想要的也是树屋。改派候选来自 Pinecone。 |
| 39–45 秒 | 针式打印机送纸，面单上划掉 Nina，标出 Leo。点击 FILE THE LABEL 关闭面单。 | 改派操作已将记录写入 Sprite 磁盘。面单显示 Saved to the Big Red Book。 |
| 45–57 秒 | 在 Ask Santa 输入 `What does Nina want?`，放大回答和检索证据。 | 只返回一条自行车愿望，下方显示 Pinecone 来源、时间和分数。 |
| 57–69 秒 | 显示 `fly sprites info` 实测状态。用新浏览器会话请求首页，展示唤醒后的 Big Red Book。 | `suspended` 变为 `running`，首页返回 HTTP 200。Nina 的自行车和 Recent Sleigh Re-routes 中的 Nina → Leo 均保留。 |
| 69–74 秒 | “Santa naps. His sweater remembers.” | 片尾保留仓库地址和比赛署名。 |

## 录制数据

Pinecone 中需要两条 `wish` 记录。

| 文档 ID | 人物 | 文本 | 创建时间 |
|---|---|---|---|
| `demo-nina-old` | Nina | Nina wants a treehouse for Christmas. | `2026-12-24T12:00:00+00:00` |
| `demo-leo-old` | Leo | Leo wants a treehouse for Christmas. | `2026-12-24T12:30:00+00:00` |

本片 Ask 的证据时间为 `2026-12-29T07:22:24+00:00`，分数为 1.22。索引中已有相同的自行车愿望，Ask 按文本去重后保留了较早的一条。Sprite 磁盘上这次写入的时间为 `08:55:39 UTC`，改派时间为 `08:56:06 UTC`。录制脚本逐字比较了休眠前后的愿望与改派记录，包括这两个时间戳。重录时日期和分数可能变化。

## 素材与剪辑

- `scripts/record_demo.sh` 管理 Fly 代理和状态恢复。`scripts/record_demo.cjs` 在 Playwright 中操作真实页面，核验两条文档 ID、来源、面单和 Ask 结果。它保存原始 WebM、两倍像素密度的操作帧、元素位置和必要的状态字段。
- `scripts/record_demo.py` 负责剪辑、字幕、像素动画和混音。警报镜头保留红色条纹，暂停循环闪烁以方便阅读。打印镜头按每 40 毫秒一帧采集页面原有的 0.8 秒进纸动画。
- `scripts/record_demo.mka` 含两条独立音轨。第一轨为 Sound 生成的英文圣诞老人旁白，第二轨为原创节日器乐。新版为开场和改派段补录台词，并插入 14 秒配乐。合成脚本调平各句旁白，降低对白下方的音乐，合成点击、打印和提示音，再限制输出峰值。

## 准备工作目录

在仓库根目录执行。渲染需要 Python 3.12、uv、npm 和带 libx264、AAC 的 FFmpeg。本机使用下列路径，其他机器可直接将 ffmpeg 与 ffprobe 加入 PATH。

```bash
export WORK=$(mktemp -d /tmp/mistle-reroute.XXXXXX)
export PATH="/nix/store/7g0xilhfw2vx2yl1g8v4jdy4dr28vmmx-ffmpeg-9.0.1/bin:$PATH"
uv venv --python 3.12 "$WORK/venv"
uv pip install --python "$WORK/venv/bin/python" numpy==2.6.0 Pillow==13.0.0 fonttools==4.69.1 brotli==1.2.1
npm install --prefix "$WORK/fonts" --ignore-scripts --no-audit --no-fund \
  @fontsource/lilita-one@6.0.0 @fontsource/atkinson-hyperlegible@6.0.0 @fontsource/press-start-2p@6.0.0
for f in "$WORK"/fonts/node_modules/@fontsource/*/files/*-latin-???-normal.woff2; do
  "$WORK/venv/bin/fonttools" ttLib.woff2 decompress "$f" -o "$WORK/fonts/$(basename "$f" .woff2).ttf"
done
```

## 选择素材来源

**复用改派版素材。** 若已有完整工作目录，直接将 WORK 指向该目录。持有单独保存的 `mistle-memory-reroute-take.tar.gz` 时，可执行 `tar -xzf /path/to/mistle-memory-reroute-take.tar.gz -C "$WORK"`。然后跳到离线合成，无需访问 Fly 或 Pinecone。

**重新录制。** 上级目录的 Nix 开发环境需能运行 Fly CLI，且有权访问 `hackmas-agent`。使用空的 capture 目录并保持端口 18080 空闲。指定的 `state-backup.json` 含 5 条旧记录，无 Nina、Leo 或改派记录。旧版备份缺少 `reroutes` 字段时按空列表处理。

```bash
export NODE_PATH=/home/inscripoem/dev/acml-moments/node_modules
export CHROME_PATH=/nix/store/pjs3c3z4kln7b54665zs78qg76qb6v44-chromium-158.0.8127.88/bin/chromium
bash scripts/record_demo.sh --capture "$WORK/capture" /tmp/mistle-demo/state-backup.json
```

录制前后脚本都会覆盖 `hackmas-agent:/home/sprite/mistle-memory/state.json`，恢复属主 `sprite:sprite`，拉回文件并用 `cmp` 校验。录制通过 `127.0.0.1:18080` 访问 Sprite 的 8080 端口。脚本提交一次 Tell，等待真实休眠，再发起 HTTP 请求唤醒 Sprite。退出时恢复备份并关闭代理。

每次 Tell 会向 Pinecone 新写入一条愿望，恢复磁盘备份不会清理索引。冲突检索按人名取前 10 条，改派检索也取前 10 条，再按礼物关键词重合数和得分排序。反复提交可能改变候选结果。

**中断处理。** 若主录像已保存、进程在等待唤醒时被强制终止，先检查代理和远端状态。仅在改派仍保存在 Sprite、旧代理已停止且本次目录有 `entries.json` 和 `main.webm` 时，执行下列续录命令。它跳过开场的备份覆盖和 Tell，只采集唤醒段，结束后照常恢复备份。

```bash
bash scripts/record_demo.sh --resume-wake "$WORK/capture" /tmp/mistle-demo/state-backup.json
```

若已生成 `restored.json`，先用 `cmp` 与原备份核对。若无法续录且远端仍有演示写入，使用上级目录的 Fly CLI 将指定备份推回相同路径，修正属主并再次拉回比对。

## 离线合成与验收

```bash
"$WORK/venv/bin/python" scripts/record_demo.py "$WORK" --preview
"$WORK/venv/bin/python" scripts/record_demo.py "$WORK"
movie="$WORK/render/mistle-memory-demo.mp4"
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,avg_frame_rate,sample_rate,channels "$movie"
ffmpeg -hide_banner -nostats -xerror -i "$movie" -af ebur128=peak=true:framelog=verbose -f null -
ffmpeg -v error -y -i "$movie" -vf 'fps=20/37,scale=368:207,tile=5x8' -frames:v 1 "$WORK/render/contact.png"
```

检查 `$WORK/render/` 中的首帧、Leo 的来源、面单收件人、Ask 证据、唤醒后的两条记录和片尾地址。试听警报、进纸声和旁白。目标为 74 秒、1280×720、25 fps、H.264 yuv420p、AAC 48 kHz 双声道。编码器启用 faststart，MP4 的 moov 位于 mdat 之前。验收后将 `mistle-memory-demo.mp4` 与 `poster.png` 一并复制到 `demo/`。
