# Mistle-Memory 实施计划（v2）

按 Orca Codex 评审意见（模型 gpt-6.3-astra，2026-12-29）和用户决策修订。

## 1. 目标与已确认决策

- 作品：Mistle-Memory，运行在 Fly.io Sprite `hackmas-agent` 上的个人圣诞记忆 agent。
- 主赛道：Ugliest Sweater Award（$1,000）；兼 Pinecone partner prize（AirPods Pro 3）。
- 已确认：
  - 接受实际支出，设 `fly sprites spend-limit set hackmas-agent 2`，缩容到 2 vCPU / 4GB。
  - Sprite URL 保持私有，提交用录屏 demo。
  - 实现完成后建公开 GitHub 仓库 `fly-hackmas-mistle-memory` 并推送。
  - 若将来需公开 URL，不介意长 URL 露出 `brandon-chang`；短 URL 与长 URL 均可使用。
- 时间安排：12-29 验证接入与核心实现；12-30 完成交互与部署；12-31 录屏并提交。截止 2027-01-01 午夜 PST。

## 2. 产品行为

页面为 1990 年代 GeoCities 风格圣诞主页（Comic Sans、闪烁灯串、跑马灯、雪花、"UNDER CONSTRUCTION"），全部资源本地，无 CDN，不做音效。

- 写入：用户输入告状/许愿/好事（如 "Ellie wants a Lego set"）。服务端分类为 wish / naughty / nice，写入 Pinecone。写入前先检索同一人的历史记忆，识别矛盾（如旧愿望与新愿望冲突）并在回复中追问。
- 提问：用户提问（如 "What does Ellie want?"）。服务端调用 Pinecone 文档检索，用检索结果组织回答。
- 名单：读取同一人的历史记忆并展示；不再做计分系统。

## 3. 架构

- Python 3 标准库，无第三方依赖；`ThreadingHTTPServer` 监听 `0.0.0.0:8080`。
- 路由：`GET /`、`GET /healthz`、`POST /api/tell`、`POST /api/ask`、`GET /api/list`。
- `app/server.py`（HTTP 与静态文件）、`app/santa.py`（分类、模板回复、Pinecone gateway 客户端，10 秒超时，失败降级不返回 500）、`app/static/`。
- `tests/test_santa.py`：标准库 unittest，用假 gateway 测试分类、检索、冲突追问和异常路径。
- `scripts/setup_index.py`、`scripts/smoke.sh`。
- 文档：`README.md`、`docs/DEMO.md`、`docs/SUBMISSION.md`；不单独写 ARCHITECTURE.md。
- 目录：项目根 `~/dev/fly-hackmas/mistle-memory/`。

## 4. Pinecone 接入

- Gateway base：`http://sprite.internal/v1/gateway/pinecone/l2g0gAP5AE2X9jYC56pCHw`（仅 Sprite 内可解析）。Sprite 内不保存 API key。
- 统一请求头：`X-Pinecone-Api-Version: 2026-10`。
- 首日先以 curl 验证：建文档 index `mistle-memory`（AWS us-east-1，字段 `text` 启用全文检索）→ 等待 ready → 写入 → 检索。
- 若 gateway 拒绝建索引，改用 Pinecone 控制台创建同一 index；不预先实现向量备选。
- 若 Documents API 在 Starter 下不可用，再评估替代方案，不提前投入时间。

## 5. Sprite 运行

- 已有 `http` 服务：port 8080，exposure `authenticated`，restart `always`；短 URL `https://hackmas-agent-e32b.sprites.app/` 与长 URL `https://http--hackmas-agent--default--brandon-chang.sprites.app/` 都指向它。
- 把应用注册到现有 `http` 服务（8080），保留原配置，不另建只走长 URL 的 `web` 服务。
- 代码位于 `/home/sprite/mistle-memory`；状态文件 `state.json` 同目录。
- 不启用 always-on，保持默认约 30 秒空闲休眠；服务在唤醒后重启。
- 实测：休眠后 HTTP 请求唤醒（冷启动最长约 60 秒）、状态保留。

## 6. 成本与安全

- 即将执行：`fly sprites spend-limit set hackmas-agent 2`；`fly sprites config update hackmas-agent --max-cpus 2 --max-ram-gb 4`（下次冷启动生效）。
- 注意：spend limit 检查间隔约 5 分钟，可能小幅超支；不覆盖休眠冷存储。
- URL 保持私有，避免陌生人读写记忆或持续唤醒。

## 7. 验收

1. 本地 unittest 通过。
2. Sprite 内 `/healthz` 返回 200。
3. `POST /api/tell` 写入后，`POST /api/ask` 能检索到对应记忆。
4. 同一人的冲突记忆能触发追问。
5. 休眠唤醒后 `state.json` 保留，外部短 URL 可访问（私有模式下以组织管理员身份）。

## 8. 风险与回滚

- Pinecone 建索引被拒：控制台建同名 index。
- 服务端口冲突：检查 `sprite-env services get http`；只改自己新增的配置。
- 成本：设 $2 限额并缩容；保持私有 URL。
- 回滚：本地删除 `mistle-memory/`；Sprite 内删除 `/home/sprite/mistle-memory` 并恢复 `http` 服务原配置；删除 index 只通过 Pinecone 控制台操作，不误删已有资源；不更改 Fly 计划。

## 9. 提交材料（按官方 Hack-mas 要求）

- 官方要求：提交代码链接、demo（视频 demo 有 bonus points）、一两句说明，通过 Google Form 提交；并在 X/Bluesky/LinkedIn/Reddit 发布短 demo 并 @flydotio。
- 官方未要求公开 Sprite URL；保持私有、录屏提交即可。
- 录屏：组织管理员浏览器访问短 URL，演示写入、冲突追问、检索回答、休眠唤醒。

## 10. 明确不做

- 不接外部模型 API；不做计分系统、音效、向量备选、独立架构文档；不改 Fly 计划与其他资源。
