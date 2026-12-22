// 画面のスクリーンショットを撮る(Playwright + システムの Chrome)。サーバー起動後に実行。PW_DIR に playwright のある node_modules の親を渡す。
import { createRequire } from "module";
const require = createRequire(process.env.PW_DIR + "/");
const { chromium } = require("playwright");
const out = "docs/images/";
const b = await chromium.launch({ channel: "chrome" });
const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
await p.goto("http://127.0.0.1:4316/");
await p.waitForTimeout(800);
await p.screenshot({ path: out + "01-hero.png" });
// アップロード → 進み具合(要約の段階を撮る)
await p.setInputFiles("#file", "samples/meeting.wav");
await p.evaluate(() => document.querySelector("#app").scrollIntoView());
await p.waitForTimeout(500);
await p.screenshot({ path: out + "02-upload.png" });
await p.click("#go");
await p.waitForSelector("#s2.active", { timeout: 300000 });
await p.waitForTimeout(1500);
await p.screenshot({ path: out + "03-progress.png" });
await p.waitForSelector("#result:not(.hidden)", { timeout: 300000 });
await p.waitForTimeout(2500);
await p.evaluate(() => window.scrollTo({ top: scrollY + document.querySelector("#result").getBoundingClientRect().top - 70, behavior: "instant" }));
await p.waitForTimeout(1200);
await p.screenshot({ path: out + "04-result.png" });
// 文字起こしの行を押して再生 → 再生位置と連動
await p.evaluate(() => document.querySelector("#tr").scrollIntoView({ block: "center", behavior: "instant" }));
await p.click('.seg[data-i="4"]');
await p.waitForTimeout(3500);
await p.screenshot({ path: out + "05-transcript-sync.png" });
const m = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
await m.goto("http://127.0.0.1:4316/");
await m.waitForTimeout(800);
await m.screenshot({ path: out + "06-mobile.png" });
await b.close();
