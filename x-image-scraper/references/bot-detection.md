# Xボット検出回避

Xはボット検出を行っているため、通常のPlaywright操作ではログインがブロックされる。以下の対策が必要。

## 1. 自動化検出を無効化

```javascript
const browser = await chromium.launchPersistentContext(userDataDir, {
  headless: false,
  args: [
    '--disable-blink-features=AutomationControlled',
    '--disable-features=IsolateOrigins,site-per-process'
  ]
});
```

## 2. navigator.webdriverをfalseに設定

```javascript
await page.addInitScript(() => {
  Object.defineProperty(navigator, 'webdriver', { get: () => false });
});
```

## 3. 人間らしい入力

`fill()`は一瞬で入力されるためNG。`keyboard.type()`で1文字ずつランダムな遅延で入力する。

```javascript
// NG
await input.fill('username');

// OK
for (const char of 'username') {
  await page.keyboard.type(char, { delay: 50 + Math.random() * 100 });
}
```

## 4. ボタンクリック前にホバー

```javascript
await button.hover();
await page.waitForTimeout(500);
await button.click();
```

## 5. ブラウザデータの永続化

`launchPersistentContext()`を使用してセッションを保存。一度ログインすれば次回以降は再ログイン不要。

```javascript
const userDataDir = path.join(__dirname, 'browser-data');
const browser = await chromium.launchPersistentContext(userDataDir, {...});
```
