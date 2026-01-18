---
name: grid-image-trimmer
description: 商品画像と価格のペアをグリッド形式の画像からトリミングするスキル。グリッド画像を分割したい時、商品画像と価格の組み合わせを切り出したい時に使用。
---

# Grid Image Trimmer

商品画像と価格のペアを正しく認識してトリミングするスキル。

## 重要: 成功のためのワークフロー

**必ず「分析 → 確認 → トリミング → 検証」の順で実行する。**

### 1. シンプルな使い方（推奨）

```python
from scripts.trim_cells import trim_manual_coordinates

# 出力ディレクトリは自動的に入力画像と同じ場所に作成される
# 例: /path/to/image.jpg → /path/to/image-trimmed/
saved = trim_manual_coordinates("/path/to/image.jpg")
print(f"保存: {len(saved)}個")
```

### 2. 構造分析が必要な場合

```python
from scripts.trim_cells import analyze_grid_structure

image, h_lines, v_lines = analyze_grid_structure("/path/to/image.jpg")
print(f"水平線: {h_lines}")
print(f"垂直線: {v_lines}")
```

### 3. カスタム出力先を指定

```python
from scripts.trim_cells import trim_manual_coordinates

saved = trim_manual_coordinates("/path/to/image.jpg", "/custom/output/dir")
```

### 4. 検証フェーズ

**全ての出力画像を確認し、画像と数字のペアが正しいか検証する。**

- 空白のみのセルがあれば削除する

問題があれば境界パラメータを調整して再実行。

## 便利な関数

| 関数 | 用途 |
|------|------|
| `trim_manual_coordinates(image)` | 自動分析でトリミング（推奨） |
| `trim_with_price(image)` | 自動で境界推定してトリミング |
| `trim_fixed_grid(image)` | 固定グリッドでトリミング |

**注意:** 全ての関数で`output_dir`は省略可能。省略時は入力画像と同じディレクトリに `{ファイル名}-trimmed/` が作成される。

## よくある問題と解決策

### 画像と数字がずれる

原因: セット区切りの位置が間違っている

解決:
1. `analyze_image_structure()`で垂直線を確認
2. 「数字の右端」の線を特定（「画像の右端」ではない）
3. `right_boundary_range`を調整

### 左右グループで結果が異なる

原因: 左右で構造が異なる（よくある）

解決:
- 左グループ: `left_boundary_index`で調整（通常は2）
- 右グループ: `right_boundary_range`で調整

## 前提条件

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install opencv-python numpy
```
