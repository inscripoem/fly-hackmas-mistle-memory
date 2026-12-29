# 演示脚本（60 秒）

目标：让评委记住一个瞬间——Santa 翻出旧愿望，质疑你为什么改口；并看到证据来自 Pinecone。

## 镜头顺序

| 时间 | 画面 | 说明 |
|---|---|---|
| 0–5 秒 | 冲突弹窗 "HO HO HOLD IT!" | 先把最抓人的瞬间亮出来：旧愿望 vs 新愿望、驯鹿鼻子闪红灯、REPLACE / KEEP BOTH 按钮 |
| 5–15 秒 | 毛衣主题主页 | 展示针织边框、像素驯鹿、金色标题、tagline "Santa naps. His sweater remembers."；在 Tell Santa 输入 `Zara wants a bicycle for Christmas.`（或点击同名示例按钮） |
| 15–30 秒 | 翻出旧愿望 | 弹窗显示旧愿望 `Zara wants a Lego set for Christmas.`，meta 标注来源 Pinecone 与日期；点开 Ask Santa 展示 "Retrieved through the Pinecone connector" 证据列表 |
| 30–40 秒 | 选择替换并验证 | 点击 **REPLACE OLD WISH**；再次 Ask "What does Zara want?"，回答只剩新愿望，旧愿望不再出现 |
| 40–52 秒 | Sprite 休眠与唤醒 | 终端 `fly sprites info` 显示 suspended；刷新页面（HTTP 请求唤醒）；Big Red Book 记录仍在（`state.json` 持久化） |
| 52–60 秒 | 收尾证据 | `fly sprites connectors find pinecone` 显示 gateway 地址；说明 Sprite 内没有 Pinecone API key；项目名 + 仓库地址 |

## 演示前准备

1. Pinecone 中已预置 `demo-zara-old`（`Zara wants a Lego set for Christmas.`），本地 `state.json` 没有 Zara 记录；点击页面第一个示例按钮 `Zara wants a bicycle` 即可稳定触发冲突弹窗，且来源显示为 Pinecone。
3. 录屏使用短 URL：`https://hackmas-agent-e32b.sprites.app/`（浏览器需登录 Fly 组织管理员）。

## 旁白草稿

> "Santa's memory lives on a Fly.io Sprite, behind a Pinecone connector. Tell him a wish and he writes it down. Change your mind, and he catches you — because he remembers the old wish. Choose what to do, ask him again, and he answers from the Big Red Book. When nobody's talking to him, the Sprite sleeps. Say hi, and he wakes up remembering everything. Santa naps. His sweater remembers."
