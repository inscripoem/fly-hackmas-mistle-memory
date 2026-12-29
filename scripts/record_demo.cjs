// Capture real interactions at device scale 2. Keep the uncut WebMs for review.
const { chromium } = require("playwright");
const { execFileSync } = require("node:child_process");
const { readFileSync, writeFileSync } = require("node:fs");
const { setTimeout: pause } = require("node:timers/promises");
const assert = require("node:assert/strict");

const take = process.argv[2];
const url = "http://127.0.0.1:18080/";
const wish = "Nina wants a bicycle for Christmas.";
const oldWish = "Nina wants a treehouse for Christmas.";
const leoWish = "Leo wants a treehouse for Christmas.";
const query = "What does Nina want?";
const settings = {
  viewport: { width: 1280, height: 720 },
  deviceScaleFactor: 2,
  recordVideo: { dir: take, size: { width: 1280, height: 720 } },
};

function status() {
  const raw = execFileSync("fly", ["sprites", "info", "-s", "hackmas-agent", "--json"],
    { encoding: "utf8", timeout: 30000 });
  const { name, status, connectors } = JSON.parse(raw);
  assert.equal(name, "hackmas-agent");
  assert(connectors.some(c => c.provider === "pinecone" && c.allowed));
  console.log(new Date().toISOString(), name, status, "Pinecone allowed");
  return { name, status };
}

async function waitForStatus(expected) {
  for (let i = 0; i < 15; i++) {
    const info = status();
    if (info.status === expected) return info;
    await pause(5000);
  }
  throw Error("Did not observe " + expected);
}

async function frame(page, name, selectors = {}) {
  const boxes = {};
  for (const [key, selector] of Object.entries(selectors)) {
    boxes[key] = await page.locator(selector).boundingBox();
    assert(boxes[key], selector);
  }
  const animations = ["sleigh", "dispatch"].includes(name) ? "disabled" : "allow";
  await page.screenshot({ animations, path: `${take}/${name}.png` });
  if (Object.keys(boxes).length) writeFileSync(`${take}/${name}.json`, JSON.stringify(boxes));
  console.log("Captured", name);
}

async function type(page, selector, value, name) {
  const field = page.locator(selector);
  await field.focus();
  for (const [i, char] of [...value].entries()) {
    await field.pressSequentially(char);
    await field.screenshot({ path: `${take}/${name}-${i + 1}.png` });
  }
}

async function click(page, selector, name) {
  const button = page.locator(selector);
  await button.hover();
  await page.mouse.down();
  await frame(page, name);
  await page.mouse.up();
}

async function openPage(context) {
  const page = await context.newPage();
  page.setDefaultTimeout(30000);
  const response = await page.goto(url, { waitUntil: "domcontentloaded", timeout: 60000 });
  assert.equal(response.status(), 200);
  await page.locator("#book-list li").first().waitFor();
  await page.evaluate(() => document.fonts.ready);
  return page;
}

async function submit(page, selector, name, endpoint) {
  const [response] = await Promise.all([
    page.waitForResponse("**/api/" + endpoint),
    click(page, selector, name),
  ]);
  assert.equal(response.status(), 200, endpoint);
  const data = await response.json();
  assert(data.ok, endpoint + " failed");
  return data;
}

async function tell(page) {
  await page.locator("main").evaluate(el => window.scrollBy(0, el.getBoundingClientRect().top - 60));
  await frame(page, "tell", { card: "main section:first-child", sample: ".sample:first-child",
    send: "#tell-form .btn" });
  await click(page, ".sample:first-child", "sample");
  assert.equal(await page.locator("#tell-text").inputValue(), wish);
  await frame(page, "filled");
  const data = await submit(page, "#tell-form .btn", "send", "tell");
  assert.equal(data.state_saved, true);
  assert.equal(data.conflict?._id, "demo-nina-old");
  await page.locator(".modal-box").waitFor();
  const meta = await page.locator("#conflict-old-meta").innerText();
  assert(meta.includes("2026-12-24T12:00:00+00:00") && meta.includes("Pinecone retrieval"));
  assert.equal(await page.locator("#conflict-old").innerText(), oldWish);
  assert.equal(await page.locator("#conflict-new").innerText(), wish);
  await frame(page, "conflict", {
    modal: ".modal-box", old: ".old-wish", meta: "#conflict-old-meta", new: ".new-wish",
    replace: "#conflict-replace", both: "#conflict-both",
  });
  await pause(350);
  await frame(page, "blink");
}

async function reroute(page) {
  const result = await submit(page, "#conflict-replace", "replace", "resolve");
  assert.equal(result.superseded_id, "demo-nina-old");
  assert.equal(result.reroute_candidates[0]?._id, "demo-leo-old");
  await page.locator("#sleigh-alert").waitFor();
  assert.equal(await page.locator("#sleigh-candidate-text").innerText(), leoWish);
  const source = await page.locator("#sleigh-candidate-meta").innerText();
  assert(source.includes("2026-12-24T12:30:00+00:00") && source.includes("Pinecone retrieval"));
  console.log("Leo", source);
  await frame(page, "sleigh", { box: ".sleigh-box",
    candidate: ".sleigh-candidate", reroute: "#sleigh-reroute" });

  // Sample the real CSS feed animation at 25 fps, independent of screenshot latency.
  await page.locator("#label-paper").evaluate(paper => {
    paper.addEventListener("animationstart", () => {
      paper.getAnimations().find(a => a.animationName === "feed")?.pause();
    }, { once: true });
  });
  const { reroute } = await submit(page, "#sleigh-reroute", "dispatch", "reroute");
  assert.equal(reroute.old_id, "demo-nina-old");
  assert.equal(reroute.to_id, "demo-leo-old");
  await page.locator("#label-printer").waitFor();
  assert.equal(await page.locator("#label-item").innerText(), oldWish);
  assert.equal(await page.locator("s#label-from").innerText(), "Nina");
  assert.equal(await page.locator("#label-to").innerText(), "Leo");
  assert.match(await page.locator("#label-status").innerText(), /Saved to the Big Red Book/);
  await page.waitForFunction(() => document.getElementById("label-paper").getAnimations()
    .some(a => a.animationName === "feed" && a.playState === "paused"));
  const paper = page.locator("#label-paper");
  const clip = await page.locator(".printer-box").boundingBox();
  for (let i = 0; i < 20; i++) {
    await paper.evaluate((el, ms) => {
      el.getAnimations().find(a => a.animationName === "feed").currentTime = ms;
    }, i * 40);
    await page.screenshot({ clip, path: `${take}/feed-${i}.png` });
  }
  await paper.evaluate(el => el.getAnimations().find(a => a.animationName === "feed").finish());
  await frame(page, "label", { box: ".printer-box", from: "#label-from",
    to: "#label-to", close: "#label-close" });
  await click(page, "#label-close", "file");
  await page.locator("#label-printer").waitFor({ state: "hidden" });
  await page.locator("#reroute-list li").filter({ hasText: "Nina -> Leo" }).waitFor();
  console.log("Saved", reroute.from_person, "->", reroute.to_person, reroute.created_at);
}

async function ask(page) {
  await page.locator("main").evaluate(el => window.scrollBy(0, el.getBoundingClientRect().top - 60));
  await frame(page, "ask", { card: "main section:nth-child(2)", input: "#ask-text", send: "#ask-form .btn" });
  await type(page, "#ask-text", query, "question");
  await frame(page, "asked");
  for (let attempt = 0; attempt < 3; attempt++) {
    await click(page, "#ask-form .btn", "consult");
    await page.locator("#ask-form .btn:enabled").waitFor();
    if (await page.locator("#ask-evidence .meta").filter({ hasText: "source: Pinecone" }).count()) break;
    await pause(3000);
  }
  const evidence = page.locator("#ask-evidence .evidence-item");
  assert.equal(await evidence.count(), 1);
  const meta = await evidence.locator(".meta").innerText();
  assert.match(meta, /source: Pinecone .* score [\d.]+/);
  assert((await evidence.innerText()).includes(wish));
  const reply = await page.locator("#ask-reply").innerText();
  assert(reply.includes(wish) && !/treehouse|Leo/i.test(reply));
  console.log("Evidence", meta);
  await frame(page, "answer", { reply: "#ask-reply", evidence: "#ask-evidence" });
}

async function book(page, name) {
  const nina = await page.locator("#book-list li").first().innerText();
  const route = await page.locator("#reroute-list li").innerText();
  assert(nina.includes(wish));
  assert(route.includes("Nina -> Leo") && route.includes(oldWish) && route.includes("now on its way to Leo"));
  await page.locator(".book").evaluate(el => el.scrollIntoView({ block: "start" }));
  await frame(page, name, { book: ".book", nina: "#book-list li:first-child",
    title: ".subbook-title", route: "#reroute-list li" });
  console.log(name, nina, route);
  return { nina, route };
}

async function mainTake(context) {
  const page = await openPage(context);
  assert.equal(await page.locator("#book-list li").count(), 5);
  assert.doesNotMatch(await page.locator("#book-list").innerText(), /Nina|Leo/i);
  assert.match(await page.locator("#reroute-list").innerText(), /No re-routed gifts yet/);
  await frame(page, "home");
  await pause(2700);
  await tell(page);
  await reroute(page);
  await ask(page);
  return book(page, "before");
}

async function record() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH,
    args: ["--no-sandbox", "--disable-gpu"] });
  try {
    const saved = take + "/entries.json";
    let entry;
    if (process.argv[3] === "--resume-wake") {
      entry = JSON.parse(readFileSync(saved, "utf8"));
    } else {
      const initial = await browser.newContext(settings);
      entry = await mainTake(initial);
      const video = initial.pages()[0].video();
      await initial.close();
      await video.saveAs(take + "/main.webm");
      await video.delete();
      writeFileSync(saved, JSON.stringify(entry));
      await pause(31000);
    }
    const asleep = await waitForStatus("suspended");
    const fresh = await browser.newContext(settings);
    const page = await openPage(fresh);
    const awake = await waitForStatus("running");
    assert.deepEqual(await book(page, "after"), entry);
    const wakeVideo = page.video();
    await fresh.close();
    await wakeVideo.saveAs(take + "/wake.webm");
    await wakeVideo.delete();
    writeFileSync(`${take}/wake.json`, JSON.stringify({ asleep, awake }));
  } finally {
    await browser.close();
  }
}

record().catch(error => { console.error(error); process.exitCode = 1; });
