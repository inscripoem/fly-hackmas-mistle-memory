# 提交材料草稿

## 一句说明

Mistle-Memory is a tacky holiday memory agent that lives on a Fly.io Sprite: tell Santa a wish or a confession, and it remembers it in Pinecone, spots conflicting wishes, and recalls them through a Sprites connector — without ever holding a Pinecone API key.

## 稍长说明

Mistle-Memory is a personal agent running on Fly.io Sprites, written in Python with no third-party dependencies. It serves a gloriously tacky 1990s Christmas homepage where you can tell Santa wishes, naughty deeds, or nice deeds. The agent classifies each entry, asks a follow-up when a person's new wish conflicts with an earlier one in Pinecone, and stores the memory in a Pinecone document index through a Sprites connector. The Pinecone API key stays in the Fly organization; the Sprite only talks to the connector gateway. State persists on the Sprite's disk across sleeps, and an HTTP request wakes the Sprite when it is idle.

## 社交平台草稿（发帖时 @flydotio）

- X / Bluesky：

  > I built Mistle-Memory for @flydotio Hack-mas: a gloriously tacky 90s Christmas page where Santa remembers your wishes via a Pinecone Sprites connector — no API key ever touches the Sprite. It spots conflicting wishes and wakes from sleep when you visit. [repo] [demo]

- LinkedIn / Reddit：可在上面基础上补充一句架构说明（Python stdlib、Pinecone Documents API via Sprites connector gateway、persistent state、auto-sleep/wake）。

## 提交清单

- [ ] 公开 Git 仓库 `fly-hackmas-mistle-memory`
- [ ] 演示视频链接
- [ ] Google Form 提交：<https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform>
- [ ] 在 X/Bluesky/LinkedIn/Reddit 发布 demo 并 @flydotio
- [ ] 截止：2027-01-01 23:59 PST（北京时间约 2027-01-02 15:59）
