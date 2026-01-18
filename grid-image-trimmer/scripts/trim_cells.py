import cv2
import numpy as np
import os
from pathlib import Path


def analyze_grid_structure(image_path):
    """画像のグリッド構造を分析する"""
    image = cv2.imread(image_path)
    if image is None:
        raise ValueError(f"画像を読み込めません: {image_path}")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)

    # 線検出
    lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=100, minLineLength=100, maxLineGap=10)

    h_lines = []
    v_lines = []

    if lines is not None:
        for line in lines:
            x1, y1, x2, y2 = line[0]
            # 水平線
            if abs(y2 - y1) < 10:
                h_lines.append((y1 + y2) // 2)
            # 垂直線
            if abs(x2 - x1) < 10:
                v_lines.append((x1 + x2) // 2)

    h_lines = sorted(list(set(h_lines)))
    v_lines = sorted(list(set(v_lines)))

    return image, h_lines, v_lines


def _cluster_values(values, gap=15):
    """近接する値をグループ化"""
    if not values:
        return []
    values = sorted(values)
    clusters = [[values[0]]]
    for v in values[1:]:
        if v - clusters[-1][-1] <= gap:
            clusters[-1].append(v)
        else:
            clusters.append([v])
    return [int(np.mean(c)) for c in clusters]


def _merge_close_lines(lines, min_gap=100, keep='last'):
    """近接する線をマージして主要な境界のみを残す

    商品画像+価格のペアを1つのセルとして扱うため、
    近接する線（価格幅程度）はマージする

    keep: 'first' = 最初の線を保持, 'last' = 最後の線を保持
    """
    if not lines or len(lines) < 2:
        return lines

    lines = sorted(lines)

    if keep == 'last':
        # 後ろから処理して、右側/下側の線を保持
        merged = [lines[-1]]
        for line in reversed(lines[:-1]):
            if merged[-1] - line >= min_gap:
                merged.append(line)
        return sorted(merged)
    else:
        # 前から処理して、左側/上側の線を保持
        merged = [lines[0]]
        for line in lines[1:]:
            if line - merged[-1] >= min_gap:
                merged.append(line)
        return merged


def _detect_table_lines(image):
    """テーブルの黒い線を検出"""
    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # 黒い線を検出（暗い部分を抽出）
    _, binary = cv2.threshold(gray, 100, 255, cv2.THRESH_BINARY_INV)

    # 水平線検出（長い水平カーネル）
    h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (width // 4, 1))
    h_lines_img = cv2.morphologyEx(binary, cv2.MORPH_OPEN, h_kernel)

    # 垂直線検出（長い垂直カーネル）
    v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, height // 4))
    v_lines_img = cv2.morphologyEx(binary, cv2.MORPH_OPEN, v_kernel)

    # 水平線のY座標を取得
    h_positions = []
    for y in range(height):
        if np.sum(h_lines_img[y, :] > 0) > width * 0.2:
            h_positions.append(y)

    # 垂直線のX座標を取得
    v_positions = []
    for x in range(width):
        if np.sum(v_lines_img[:, x] > 0) > height * 0.2:
            v_positions.append(x)

    h_lines = _cluster_values(h_positions, gap=10)
    v_lines = _cluster_values(v_positions, gap=10)

    return h_lines, v_lines


def _detect_grid_boundaries(image):
    """グリッド境界を自動検出（主要な境界線のみ）"""
    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150)

    # 水平境界（各行のエッジ量で検出）
    h_edge_counts = []
    for y in range(height):
        h_edge_counts.append(np.sum(edges[y, :] > 0))

    # 垂直境界（各列のエッジ量で検出）
    v_edge_counts = []
    for x in range(width):
        v_edge_counts.append(np.sum(edges[:, x] > 0))

    # 高い閾値で主要な境界線のみを検出
    h_threshold = width * 0.4  # 40%以上
    v_threshold = height * 0.4  # 40%以上

    h_candidates = [y for y, count in enumerate(h_edge_counts) if count > h_threshold]
    v_candidates = [x for x, count in enumerate(v_edge_counts) if count > v_threshold]

    h_lines = _cluster_values(h_candidates, gap=30)
    v_lines = _cluster_values(v_candidates, gap=30)

    return h_lines, v_lines


def _find_center_gap(v_lines, width):
    """左右グループの間のギャップを検出"""
    mid = width // 2

    # 中央付近で最大のギャップを探す
    max_gap = 0
    left_end = mid
    right_start = mid

    for i in range(len(v_lines) - 1):
        if v_lines[i] < mid < v_lines[i + 1]:
            gap = v_lines[i + 1] - v_lines[i]
            if gap > max_gap:
                max_gap = gap
                left_end = v_lines[i]
                right_start = v_lines[i + 1]

    # ギャップが見つからない場合は中央で分割
    if max_gap < width * 0.05:
        left_end = int(width * 0.45)
        right_start = int(width * 0.55)

    return left_end, right_start


def _estimate_grid_size(h_lines, v_lines, left_end, right_start, width, height):
    """行数と列数を推定"""
    # 検出された水平境界から行数を推定
    valid_h = [h for h in h_lines if 30 < h < height - 30]

    # 行数の推定: 境界線の数 + 1、または高さから推定
    if len(valid_h) >= 2:
        # 境界線間の間隔から行の高さを推定
        intervals = []
        all_h = [0] + sorted(valid_h) + [height]
        for i in range(len(all_h) - 1):
            intervals.append(all_h[i + 1] - all_h[i])
        avg_row_height = np.median(intervals)
        num_rows = max(3, min(6, round(height / avg_row_height)))
    else:
        # 典型的なセルの高さ（150-200px）から推定
        num_rows = max(3, min(6, round(height / 170)))

    # 左グループの列数を推定
    left_width = left_end
    # 典型的なセルの幅（150-200px）から推定
    num_left_cols = max(2, min(4, round(left_width / 170)))

    # 右グループの列数を推定
    right_width = width - right_start
    num_right_cols = max(2, min(4, round(right_width / 170)))

    return num_rows, num_left_cols, num_right_cols


def _is_blank_cell(cell, brightness_threshold=245, variance_threshold=100, edge_threshold=0.01):
    """セルが空白（ほぼ白い/均一な色）かどうかを判定

    Args:
        cell: 画像のセル（BGR形式）
        brightness_threshold: この値以上の平均輝度は空白とみなす（0-255）
        variance_threshold: この値以下の分散は均一とみなす
        edge_threshold: この割合以下のエッジ量は空白とみなす

    Returns:
        True if blank, False otherwise
    """
    if cell is None or cell.size == 0:
        return True

    gray = cv2.cvtColor(cell, cv2.COLOR_BGR2GRAY)

    # 1. 平均輝度チェック（ほぼ白いか）
    mean_brightness = np.mean(gray)
    if mean_brightness > brightness_threshold:
        return True

    # 2. 分散チェック（均一な色か）
    variance = np.var(gray)
    if variance < variance_threshold:
        return True

    # 3. エッジ量チェック（コンテンツがあるか）
    edges = cv2.Canny(gray, 50, 150)
    edge_ratio = np.sum(edges > 0) / edges.size
    if edge_ratio < edge_threshold:
        return True

    return False


def _find_best_row_boundaries(h_lines, num_rows, height):
    """検出された境界線を使って最適な行境界を決定"""
    # 理想的な均等分割
    ideal = [height * i // num_rows for i in range(num_rows + 1)]

    # 検出された境界線から最も近いものを選択
    boundaries = [0]
    for target in ideal[1:-1]:
        # targetに最も近い検出された境界線を探す
        best = target
        min_dist = 50  # 50px以内なら採用
        for h in h_lines:
            dist = abs(h - target)
            if dist < min_dist:
                min_dist = dist
                best = h
        boundaries.append(best)
    boundaries.append(height)

    return boundaries


def trim_manual_coordinates(image_path, output_dir=None):
    """自動でグリッド構造を検出してトリミング

    様々なパターンの画像に対応：
    - テーブルの黒い線を優先的に使用
    - 行数・列数を自動推定
    - 左右グループの境界を自動検出
    - 価格と商品画像が切れないようにトリミング
    """
    image = cv2.imread(image_path)
    if image is None:
        raise ValueError(f"画像を読み込めません: {image_path}")

    height, width = image.shape[:2]

    # 出力ディレクトリの設定
    if output_dir is None:
        input_path = Path(image_path)
        output_dir = input_path.parent / f"{input_path.stem}-trimmed"

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # テーブルの黒い線を検出（優先）
    table_h, table_v = _detect_table_lines(image)

    # エッジベースの境界も検出
    edge_h, edge_v = _detect_grid_boundaries(image)

    # テーブル線があればそれを使用、なければエッジベース
    h_lines = table_h if len(table_h) >= 2 else edge_h
    v_lines = table_v if len(table_v) >= 2 else edge_v

    # 先に中央のギャップを検出（マージ前に実行）
    left_end, right_start = _find_center_gap(v_lines, width)

    # 左右グループに分けてからマージ（中央のギャップを保護）
    min_cell_width = width // 10  # 最小セル幅
    min_cell_height = height // 8  # 最小セル高さ

    left_v_raw = [v for v in v_lines if v <= left_end]
    right_v_raw = [v for v in v_lines if v >= right_start]

    # 各グループ内でマージ（垂直線は右端を保持して画像+価格のペアを維持）
    left_v_merged = _merge_close_lines(left_v_raw, min_gap=min_cell_width, keep='last')
    right_v_merged = _merge_close_lines(right_v_raw, min_gap=min_cell_width, keep='last')
    h_lines = _merge_close_lines(h_lines, min_gap=min_cell_height, keep='last')

    # マージ後の垂直線を結合
    v_lines = sorted(set(left_v_merged + right_v_merged))

    # 左右端のマージン線を除外（幅の3%以内は除外）
    h_margin = int(width * 0.03)

    # 左グループの垂直境界（テーブル線を使用）
    left_v_lines = [v for v in v_lines if h_margin < v < left_end - 20]
    if len(left_v_lines) >= 1:
        # テーブル線がある場合はそれを使用
        left_v = [0] + left_v_lines + [left_end]
        left_v = sorted(list(set(left_v)))
        num_left_cols = len(left_v) - 1
    else:
        # 均等分割
        num_left_cols = max(2, min(4, round(left_end / 170)))
        left_v = [left_end * i // num_left_cols for i in range(num_left_cols + 1)]

    # 右グループの垂直境界（テーブル線を使用）
    right_v_lines = [v for v in v_lines if right_start + 20 < v < width - h_margin]
    if len(right_v_lines) >= 1:
        right_v = [right_start] + right_v_lines + [width]
        right_v = sorted(list(set(right_v)))
        num_right_cols = len(right_v) - 1
    else:
        num_right_cols = max(2, min(4, round((width - right_start) / 170)))
        right_v = [right_start + (width - right_start) * i // num_right_cols for i in range(num_right_cols + 1)]

    # 水平境界（テーブル線を使用）
    # 上端・下端のマージン線を除外（高さの5%以内は除外）
    margin = int(height * 0.05)
    valid_h = [h for h in h_lines if margin < h < height - margin]
    if len(valid_h) >= 2:
        row_boundaries = [0] + valid_h + [height]
        row_boundaries = sorted(list(set(row_boundaries)))
        num_rows = len(row_boundaries) - 1
    else:
        num_rows = max(3, min(6, round(height / 170)))
        row_boundaries = [height * i // num_rows for i in range(num_rows + 1)]

    saved_files = []
    cell_index = 1

    # 左グループをトリミング
    for row in range(num_rows):
        y1 = row_boundaries[row]
        y2 = row_boundaries[row + 1]
        for col in range(num_left_cols):
            x1 = left_v[col]
            x2 = left_v[col + 1]

            # セルが小さすぎる場合はスキップ
            if x2 - x1 < 50 or y2 - y1 < 50:
                continue

            cell = image[y1:y2, x1:x2]

            if cell.size > 0 and not _is_blank_cell(cell):
                output_path = output_dir / f"cell_{cell_index:02d}_left_r{row+1}c{col+1}.jpg"
                cv2.imwrite(str(output_path), cell)
                saved_files.append(str(output_path))
                cell_index += 1

    # 右グループをトリミング
    for row in range(num_rows):
        y1 = row_boundaries[row]
        y2 = row_boundaries[row + 1]
        for col in range(num_right_cols):
            x1 = right_v[col]
            x2 = right_v[col + 1]

            # セルが小さすぎる場合はスキップ
            if x2 - x1 < 50 or y2 - y1 < 50:
                continue

            cell = image[y1:y2, x1:x2]

            if cell.size > 0 and not _is_blank_cell(cell):
                output_path = output_dir / f"cell_{cell_index:02d}_right_r{row+1}c{col+1}.jpg"
                cv2.imwrite(str(output_path), cell)
                saved_files.append(str(output_path))
                cell_index += 1

    return saved_files


def trim_with_price(image_path, output_dir=None):
    """価格情報も含めてトリミング"""
    return trim_manual_coordinates(image_path, output_dir)


def trim_fixed_grid(image_path, output_dir=None, rows=3, cols=4):
    """固定グリッドでトリミング"""
    image = cv2.imread(image_path)
    if image is None:
        raise ValueError(f"画像を読み込めません: {image_path}")

    height, width = image.shape[:2]

    if output_dir is None:
        input_path = Path(image_path)
        output_dir = input_path.parent / f"{input_path.stem}-trimmed"

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    cell_height = height // rows
    cell_width = width // cols

    saved_files = []
    cell_index = 1

    for row in range(rows):
        for col in range(cols):
            y1 = row * cell_height
            y2 = (row + 1) * cell_height
            x1 = col * cell_width
            x2 = (col + 1) * cell_width

            cell = image[y1:y2, x1:x2]

            if cell.size > 0 and not _is_blank_cell(cell):
                output_path = output_dir / f"cell_{cell_index:02d}.jpg"
                cv2.imwrite(str(output_path), cell)
                saved_files.append(str(output_path))
                cell_index += 1

    return saved_files
