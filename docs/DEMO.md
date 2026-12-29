# 演示脚本（约 60 秒）

1. 展示 Sprite 状态（终端）：
   - `fly sprites info`：显示 `hackmas-agent`、短 URL、服务 `http 8080/http`、Connectors 为 Pinecone。
   - `fly sprites config`：显示 2 CPU / 4GB。
2. 浏览器打开短 URL（已登录 Fly 组织管理员）：
   - 展示土味圣诞主页：闪烁灯串、跑马灯、UNDER CONSTRUCTION、Big Red Book。
3. 在 "Tell Santa Something" 输入：
   - `Milo wants a robot dog for Christmas.` → 返回圣诞老人回复。
   - `Ellie wants a Lego set for Christmas.` → 首次写入。
   - `Ellie wants a bicycle for Christmas.` → 展示冲突追问：agent 发现 Ellie 之前的愿望并询问是更新还是第二个愿望。
4. 在 "Ask Santa" 输入：
   - `What does Milo want?` → 展示通过 Pinecone connector 检索到的回答。
5. 说明 connector 安全：
   - Sprite 内没有 Pinecone API key；请求走 `http://sprite.internal/v1/gateway/pinecone/l2g0gAP5AE2X9jYC56pCHw`。
6. 展示休眠与持久化：
   - 等待约 30 秒，`fly sprites info` 显示 `suspended`；
   - 刷新网页，Sprite 被 HTTP 请求唤醒；
   - Big Red Book 列表仍在（`state.json` 保存在 Sprite 磁盘）。
7. 结束画面：项目名 + 仓库地址 + "Built for Fly.io Hack-mas 2026"。
