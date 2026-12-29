# 提交材料草稿

## Tagline

> Santa naps. His sweater remembers.

## 一句说明

Mistle-Memory is a gloriously tacky holiday memory agent that lives on a Fly.io Sprite: tell Santa a wish and he remembers it in Pinecone (through a Sprites connector, with no API key in the Sprite), catch a changed wish with an old-vs-new "HO HO HOLD IT!" dialog, choose which one stays, and ask him later to recall it — even after the Sprite goes to sleep.

## 稍长说明

Mistle-Memory is a personal agent running on Fly.io Sprites, written in Python with no third-party dependencies. It serves a 1990s Christmas homepage where you can tell Santa wishes, naughty deeds, or nice deeds. Every memory is written to a Pinecone document index through a Sprites connector; the Pinecone API key stays in the Fly organization and never enters the Sprite. When a new wish conflicts with an older wish for the same person, Santa pops up a tacky "HO HO HOLD IT!" dialog with both wishes and lets you choose: replace the old wish or keep both. Ask Santa anything afterwards and he answers from the Big Red Book with visible Pinecone retrieval evidence. State persists on the Sprite's disk across sleeps, and an HTTP request wakes the Sprite when it is idle.

## 社交平台草稿（发帖时 @flydotio）

- X / Bluesky：

  > I built Mistle-Memory for @flydotio Hack-mas: a gloriously tacky 90s Christmas page where Santa remembers your wishes via a Pinecone Sprites connector — no API key ever touches the Sprite. Change your mind and he catches you with an old-vs-new wish dialog. Santa naps. His sweater remembers. [repo] [demo]

- LinkedIn / Reddit：在上面基础上补充架构说明（Python stdlib、Pinecone Documents API via Sprites connector gateway、persistent state、auto-sleep/wake）。

## 提交清单

- [ ] 公开 Git 仓库 `fly-hackmas-mistle-memory`：<https://github.com/inscripoem/fly-hackmas-mistle-memory>
- [ ] 演示视频链接
- [ ] Google Form 提交：<https://docs.google.com/forms/d/e/1FAIpQLSfyfa0GMCBakU0rt54H54aFKYaVroS7R0yL96fNtbItREuRxg/viewform>
- [ ] 在 X/Bluesky/LinkedIn/Reddit 发布 demo 并 @flydotio
- [ ] 截止：2027-01-01 23:59 PST（北京时间约 2027-01-02 15:59）
