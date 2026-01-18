const { chromium } = require('playwright');
const path = require('path');

// === 設定（環境変数から取得） ===
const USERNAME = process.env.X_USERNAME;
const PASSWORD = process.env.X_PASSWORD;

if (!USERNAME || !PASSWORD) {
  console.error('環境変数 X_USERNAME と X_PASSWORD を設定してください');
  console.error('例: X_USERNAME=your_name X_PASSWORD=your_pass node scripts/login-x.js');
  process.exit(1);
}

async function loginX() {
  // 重要: browser-dataを新規作成する場合は事前に削除
  // rm -rf browser-data && node scripts/login-x.js
  const userDataDir = path.join(__dirname, '..', 'browser-data');

  // ボット検出回避設定
  const browser = await chromium.launchPersistentContext(userDataDir, {
    headless: false,
    viewport: { width: 1400, height: 900 },
    args: [
      '--disable-blink-features=AutomationControlled',  // 重要: 自動化検出を無効化
      '--disable-features=IsolateOrigins,site-per-process'
    ]
  });

  const page = browser.pages()[0] || await browser.newPage();

  // 重要: navigator.webdriverをfalseに
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'webdriver', { get: () => false });
  });

  console.log('Xにログイン中...');
  await page.goto('https://x.com/login', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(3000);

  // ユーザー名入力
  console.log('ユーザー名を入力...');
  const usernameInput = page.locator('input[autocomplete="username"]');
  await usernameInput.waitFor({ timeout: 10000 });
  await usernameInput.click();
  await page.waitForTimeout(300);

  // 重要: 1文字ずつランダムな遅延で入力（fill()は使わない）
  for (const char of USERNAME) {
    await page.keyboard.type(char, { delay: 50 + Math.random() * 100 });
  }
  await page.waitForTimeout(1000);

  // 「次へ」ボタンをクリック
  console.log('次へボタンをクリック...');
  const nextButton = page.locator('button:has-text("次へ")');
  await nextButton.hover();  // 重要: クリック前にホバー
  await page.waitForTimeout(500);
  await nextButton.click();
  await page.waitForTimeout(3000);

  // パスワード入力
  console.log('パスワードを入力...');
  // 重要: input[type="password"] を使用（input[name="password"]ではない）
  const passwordInput = page.locator('input[type="password"]');
  await passwordInput.waitFor({ timeout: 10000 });
  await passwordInput.click();
  await page.waitForTimeout(300);

  // 重要: 1文字ずつランダムな遅延で入力
  for (const char of PASSWORD) {
    await page.keyboard.type(char, { delay: 50 + Math.random() * 100 });
  }
  await page.waitForTimeout(1000);

  // ログインボタンをクリック
  console.log('ログインボタンをクリック...');
  const loginButton = page.locator('button:has-text("ログイン")');
  await loginButton.hover();  // 重要: クリック前にホバー
  await page.waitForTimeout(500);
  await loginButton.click();
  await page.waitForTimeout(5000);

  console.log('ログイン処理完了！');
  await browser.close();
}

loginX().catch(console.error);
