# Mistle-Memory

> Santa naps. His sweater remembers.

Santa's Naughty-or-Nice Memory Machine — 一个运行在 Fly.io Sprite 上的个人圣诞记忆 agent，为 Hack-mas 2026 构建。

## 它做什么

- 你在土味 1990 年代圣诞主页写下愿望、告状或好事，例如 "Ellie wants a Lego set for Christmas."；页面提供 3 个一键示例按钮。
- agent 判断类别（wish / naughty / nice）与人物，先通过 Pinecone 检索同一人的历史愿望，识别矛盾并弹出 Windows 95 风格 **HO HO HOLD IT!** 对话框：展示旧愿望（含日期与来源）与新愿望，提供 **REPLACE OLD WISH** / **KEEP BOTH**。选择“替换”后旧愿望被标记为 superseded，之后提问只返回新愿望。
- 选择替换后，agent 会用旧愿望文本再次检索 Pinecone，寻找仍然想要同一礼物的其他人；找到后弹出 **STOP THE SLEIGH!** 紧急改派面板（展示候选人的原始愿望、日期与 Pinecone 来源），可 **RE-ROUTE GIFT** 或 **KEEP IT IN THE SLEIGH**。改派会通过虚构的 North Pole Express 针式打印机生成面单（旧收件人划掉，新收件人高亮），并持久化到 Big Red Book 的 Recent Sleigh Re-routes 列表。
- 你提问时，agent 通过 Pinecone connector 检索 Big Red Book，回答下方展示检索证据（来源 Pinecone / Sprite disk、日期、分数）。
- 页面与状态由 Sprite 上的 Python 服务提供；Sprite 空闲时自动休眠，HTTP 请求唤醒。

## 架构

- Python 3 标准库，无第三方依赖。
- `app/server.py`：`ThreadingHTTPServer`，监听 `0.0.0.0:8080`。
  - `GET /`、`GET /style.css`、`GET /app.js`
  - `GET /healthz`
  - `POST /api/tell`：`{"text": "..."}`
  - `POST /api/ask`：`{"question": "..."}`
  - `POST /api/resolve`：`{"new_id": "...", "old_id": "...", "action": "replace"|"both", "old_text": "..."}`；replace 时返回 `reroute_candidates`
  - `POST /api/reroute`：`{"old_id": "...", "old_text": "...", "to_id": "...", "to_text": "...", "to_person": "..."}`
  - `GET /api/list`：返回 `entries` 与 `reroutes`
- `app/santa.py`：分类、人物提取、Pinecone gateway 客户端、本地状态存储（`records` + `superseded` + `reroutes`）、改派候选检索。
- `app/static/`：土味圣诞界面（无外部资源）。
- `tests/test_santa.py`：标准库 unittest，使用假 gateway。
- `scripts/setup_index.py`：幂等创建 Pinecone 文档索引。
- `scripts/smoke.sh`：对运行中的服务做冒烟测试。

### Pinecone connector

- Gateway：`http://sprite.internal/v1/gateway/pinecone/l2g0gAP5AE2X9jYC56pCHw`（仅在 Sprite 内可解析）。
- 索引：`mistle-memory`，Documents API，`text` 字段启用 BM25 全文检索，AWS us-east-1。
- 请求头：`X-Pinecone-Api-Version: 2026-10`。
- **Sprite 内不保存 Pinecone API key**；凭据由组织 connector 保存，gateway 注入。
- 检索使用 `include_fields` 返回 `text`、`person`、`kind`、`created_at`；跨人物/按人物过滤使用元数据字段 `person`。
- 网关在索引刚解析时可能返回一次 502，客户端对 502/503/504 线性退避重试 3 次。

### 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `HOST` | `0.0.0.0` | 监听地址 |
| `PORT` | `8080` | 监听端口 |
| `PINECONE_GATEWAY` | 上述 gateway | connector gateway base |
| `PINECONE_INDEX` | `mistle-memory` | 索引名 |
| `MISTLE_STATE` | `<repo>/state.json` | 本地 Big Red Book 文件 |

## 本地测试

```sh
cd ~/dev/fly-hackmas/mistle-memory
python3 -m unittest discover -s tests -v
```

本地无法访问 `sprite.internal`，因此集成测试在 Sprite 内进行。

## 部署到 Sprite

在 `~/dev/fly-hackmas` 下运行（devshell 提供 flyctl v0.5.40）：

```sh
# 上传代码
nix develop -c fly sprites file push -s hackmas-agent -p -r ./mistle-memory/app /home/sprite/mistle-memory/app
# 修正文件属主（file push 以 root 写入）
nix develop -c fly sprites exec -- sudo chown -R sprite:sprite /home/sprite/mistle-memory
# 注册/更新 http 服务（短 URL 指向该服务）
nix develop -c fly sprites services register -o personal -s hackmas-agent http \
  --port 8080 --protocol http --restart always --cwd /home/sprite/mistle-memory \
  -- python3 app/server.py
```

验证：

```sh
nix develop -c fly sprites services status -s hackmas-agent http
nix develop -c fly sprites exec -- curl -sS http://127.0.0.1:8080/healthz
```

服务在唤醒时启动；普通访问地址：

- 短 URL：`https://hackmas-agent-e32b.sprites.app/`
- 长 URL：`https://http--hackmas-agent--default--brandon-chang.sprites.app/`

两者都需要 Fly.io 登录（组织管理员可访问）或组织 token。

## 演示数据

- `demo-nina-old`：Nina wants a treehouse for Christmas.（`2026-12-24T12:00:00+00:00`）
- `demo-leo-old`：Leo wants a treehouse for Christmas.（`2026-12-24T12:30:00+00:00`）
- 页面点击第一个示例 `Nina wants a bicycle` → 冲突（旧愿望 treehouse）→ REPLACE OLD WISH → STOP THE SLEIGH（候选人 Leo）→ RE-ROUTE GIFT → 面单 Nina -> Leo。

## 初始化索引

```sh
nix develop -c fly sprites exec -- python3 /home/sprite/mistle-memory/scripts/setup_index.py --seed
```
