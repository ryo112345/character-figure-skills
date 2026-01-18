const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");
const https = require("https");

// === 設定 ===
const POST_URL = "https://x.com/Atsushik47/status/2004372967220985856";
const SAVE_BASE_DIR = path.join(process.env.HOME, "Desktop", "x-images");

// === 認証情報（環境変数から取得） ===
const USERNAME = process.env.X_USERNAME;
const PASSWORD = process.env.X_PASSWORD;

/**
 * 画像をダウンロードして保存
 */
async function downloadImage(url, filepath) {
  return new Promise((resolve, reject) => {
    const file = fs.createWriteStream(filepath);
    https
      .get(url, (response) => {
        if (response.statusCode === 301 || response.statusCode === 302) {
          // リダイレクト対応
          https
            .get(response.headers.location, (res) => {
              res.pipe(file);
              file.on("finish", () => {
                file.close();
                resolve();
              });
            })
            .on("error", reject);
        } else {
          response.pipe(file);
          file.on("finish", () => {
            file.close();
            resolve();
          });
        }
      })
      .on("error", (err) => {
        fs.unlink(filepath, () => {});
        reject(err);
      });
  });
}

async function scrapeXImages() {
  if (!USERNAME || !PASSWORD) {
    console.error("環境変数 X_USERNAME と X_PASSWORD を設定してください");
    process.exit(1);
  }

  const userDataDir = path.join(__dirname, "..", "browser-data");

  const browser = await chromium.launchPersistentContext(userDataDir, {
    headless: false,
    viewport: { width: 1440, height: 900 },
    args: [
      "--disable-blink-features=AutomationControlled",
      "--disable-features=IsolateOrigins,site-per-process",
    ],
  });

  const page = browser.pages()[0] || (await browser.newPage());

  await page.addInitScript(() => {
    Object.defineProperty(navigator, "webdriver", { get: () => false });
  });

  // === ログイン状態確認 ===
  console.log("ログイン状態を確認中...");
  await page.goto("https://x.com/home", {
    waitUntil: "domcontentloaded",
    timeout: 60000,
  });
  await page.waitForTimeout(3000);

  const isLoggedIn = await page
    .locator('[data-testid="primaryColumn"]')
    .isVisible({ timeout: 5000 })
    .catch(() => false);

  if (isLoggedIn) {
    console.log("ログイン済み\n");
  } else {
    // === ログイン処理 ===
    console.log("ログインが必要です。ログイン中...");
    await page.goto("https://x.com/login", {
      waitUntil: "domcontentloaded",
      timeout: 60000,
    });
    await page.waitForTimeout(3000);

    // ユーザー名入力
    console.log("ユーザー名を入力...");
    const usernameInput = page.locator('input[autocomplete="username"]');
    await usernameInput.waitFor({ timeout: 10000 });
    await usernameInput.click();
    await page.waitForTimeout(300);

    for (const char of USERNAME) {
      await page.keyboard.type(char, { delay: 50 + Math.random() * 100 });
    }
    await page.waitForTimeout(1000);

    // 「次へ」ボタンをクリック
    console.log("次へボタンをクリック...");
    const nextButton = page.locator('button:has-text("次へ")');
    await nextButton.hover();
    await page.waitForTimeout(500);
    await nextButton.click();
    await page.waitForTimeout(3000);

    // パスワード入力
    console.log("パスワードを入力...");
    const passwordInput = page.locator('input[type="password"]');
    await passwordInput.waitFor({ timeout: 10000 });
    await passwordInput.click();
    await page.waitForTimeout(300);

    for (const char of PASSWORD) {
      await page.keyboard.type(char, { delay: 50 + Math.random() * 100 });
    }
    await page.waitForTimeout(1000);

    // ログインボタンをクリック
    console.log("ログインボタンをクリック...");
    const loginButton = page.locator('button:has-text("ログイン")');
    await loginButton.hover();
    await page.waitForTimeout(500);
    await loginButton.click();
    await page.waitForTimeout(5000);

    console.log("ログイン完了！\n");
  }

  // === ポストにアクセス ===
  console.log(`アクセス中: ${POST_URL}`);
  await page.goto(POST_URL, { waitUntil: "domcontentloaded", timeout: 60000 });
  await page.waitForTimeout(5000);

  // ポストの日付を取得
  const postDate = await page.evaluate(() => {
    const timeElement = document.querySelector("article time");
    if (timeElement) {
      const datetime = timeElement.getAttribute("datetime");
      if (datetime) {
        const date = new Date(datetime);
        const year = date.getFullYear();
        const month = String(date.getMonth() + 1).padStart(2, "0");
        const day = String(date.getDate()).padStart(2, "0");
        return `${year}-${month}-${day}`;
      }
    }
    return null;
  });

  console.log(`ポストの日付: ${postDate}`);
  const saveDir = path.join(SAVE_BASE_DIR, postDate || "unknown-date");

  if (!fs.existsSync(saveDir)) {
    fs.mkdirSync(saveDir, { recursive: true });
  }

  // メインポストの画像を探す
  const mainArticle = page.locator("article").first();
  const images = await mainArticle
    .locator('img[src*="pbs.twimg.com/media"]')
    .all();

  if (images.length === 0) {
    console.error("画像が見つかりませんでした");
    await browser.close();
    return;
  }

  console.log(`メインポストに画像が ${images.length} 枚見つかりました`);

  // === Edit imageビューを開いて全画像を取得 ===
  console.log("\n画像ビューアを開いています...");
  await images[0].click();
  await page.waitForTimeout(3000);

  // "Edit image" ボタンをクリック
  const editButton = page.locator('[aria-label="Edit image"]');
  const hasEditButton = await editButton
    .isVisible({ timeout: 3000 })
    .catch(() => false);

  if (hasEditButton) {
    console.log("Edit imageビューを開いています...");
    await editButton.click();
    await page.waitForTimeout(3000);
  }

  // 全画像URLを取得（重複排除）
  const allImages = await page.locator("img").all();
  const imageUrls = [];

  for (const img of allImages) {
    const src = await img.getAttribute("src").catch(() => "");
    if (src && src.includes("pbs.twimg.com/media")) {
      // 最大解像度に変換
      let highResUrl = src;
      if (src.includes("name=")) {
        highResUrl = src.replace(/name=\w+/, "name=orig");
      }
      if (!imageUrls.includes(highResUrl)) {
        imageUrls.push(highResUrl);
      }
    }
  }

  console.log(`\n=== 画像ダウンロード (${imageUrls.length}枚) ===`);

  // 画像をダウンロード
  for (let i = 0; i < imageUrls.length; i++) {
    const url = imageUrls[i];
    const ext = url.includes("format=png") ? "png" : "jpg";
    const filepath = path.join(
      saveDir,
      `image-${String(i + 1).padStart(2, "0")}.${ext}`,
    );

    try {
      await downloadImage(url, filepath);
      console.log(
        `  [${i + 1}/${imageUrls.length}] 保存完了: ${path.basename(filepath)}`,
      );
    } catch (err) {
      console.error(
        `  [${i + 1}/${imageUrls.length}] 保存失敗: ${err.message}`,
      );
    }
  }

  console.log(`\n=== 完了 ===`);
  console.log(`保存先: ${saveDir}`);
  console.log(`合計画像数: ${imageUrls.length}`);

  await browser.close();
}

scrapeXImages().catch(console.error);
