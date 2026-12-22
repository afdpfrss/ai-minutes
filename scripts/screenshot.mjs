// 画面のスクリーンショットを撮る(Playwright + システムの Chrome)。サーバー起動後に実行。
import { createRequire } from "module";
const require = createRequire(process.env.PW_DIR + "/");
const { chromium } = require("playwright");
const b = await chromium.launch({ channel: "chrome" });
const p = await b.newPage({ viewport: { width: 1100, height: 900 } });
await p.goto("http://127.0.0.1:4316/");
await p.screenshot({ path: "docs/images/01-upload.png" });
await p.setInputFiles("#file", "samples/meeting.wav");
await p.click("#go");
await p.waitForSelector("#prog:not(.hidden)");
await p.waitForTimeout(8000);
await p.screenshot({ path: "docs/images/02-progress.png" });
await p.waitForSelector("#result:not(.hidden)", { timeout: 300000 });
await p.screenshot({ path: "docs/images/03-result.png", fullPage: true });
await b.close();
