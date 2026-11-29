#!/usr/bin/env python3
"""
合并 export_with_base_material.py 输出的所有子表格为一个大表格。

遍历每个子文件夹，读取 extra_data_with_base_metal_filler.xlsx，
添加来源文档列后纵向合并，输出为一个总表。

用法:
    python merge_all_tables.py
    python merge_all_tables.py --input-dir output_test --output merged_all.xlsx
    python merge_all_tables.py --input-dir output_test_bm_xlsx --output merged_all.xlsx
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def merge_tables(input_dir: str, output_file: str):
    """合并所有子目录中的 extra_data_with_base_metal.xlsx 为一个大表。"""
    root = Path(input_dir)
    if not root.exists():
        print(f"错误: 输入目录不存在: {root}")
        sys.exit(1)

    # 按优先级尝试多个文件名
    candidate_names = [
        "extra_data_with_base_metal_filler.xlsx",
        "deep_results_with_base_metal_filler.xlsx",
    ]

    # 收集所有 xlsx 文件
    files_to_merge = []
    skipped = 0
    for subdir in sorted(root.iterdir()):
        if not subdir.is_dir():
            continue
        found = False
        for fname in candidate_names:
            xlsx_path = subdir / fname
            if xlsx_path.exists():
                files_to_merge.append((subdir.name, xlsx_path))
                found = True
                break
        if not found:
            print(f"[WARN] {subdir.name}: 未找到 xlsx 文件 ({', '.join(candidate_names)})")
            skipped += 1

    if not files_to_merge:
        print(f"错误: 在 {root} 下未找到任何可合并的 xlsx 文件")
        sys.exit(1)

    if skipped:
        print(f"跳过 {skipped} 个缺少 xlsx 文件的子文件夹")

    print(f"找到 {len(files_to_merge)} 个文件待合并")

    # 尝试用 pandas（最方便），否则回退到 openpyxl
    try:
        import pandas as pd
        _merge_with_pandas(files_to_merge, output_file)
    except ImportError:
        print("pandas 未安装，使用 openpyxl 回退模式（较慢）")
        print("建议安装 pandas 以获得更好性能: pip install pandas")
        _merge_with_openpyxl(files_to_merge, output_file)

    print(f"\n合并完成: {output_file}")


def _merge_with_pandas(files_to_merge: list[tuple[str, Path]], output_file: str):
    import pandas as pd

    all_dfs = []
    for doc_name, xlsx_path in files_to_merge:
        df = pd.read_excel(xlsx_path, sheet_name=0)
        # 在首列插入来源文档名
        df.insert(0, "source_document", doc_name)
        all_dfs.append(df)
        print(f"  [OK] {doc_name}: {len(df)} 行")

    merged = pd.concat(all_dfs, ignore_index=True)
    merged.to_excel(output_file, index=False, engine="openpyxl")
    print(f"总计: {len(merged)} 行, {len(merged.columns)} 列")


def _merge_with_openpyxl(files_to_merge: list[tuple[str, Path]], output_file: str):
    from openpyxl import Workbook, load_workbook

    wb_out = Workbook()
    ws_out = wb_out.active
    ws_out.title = "合并结果"

    headers_written = False
    total_rows = 0

    for doc_name, xlsx_path in files_to_merge:
        wb = load_workbook(xlsx_path, data_only=True)
        ws = wb.active

        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            print(f"  [SKIP] {doc_name}: 空表")
            continue

        if not headers_written:
            # 写入表头：source_document + 原始表头
            headers = ["source_document"] + list(rows[0])
            ws_out.append(headers)
            headers_written = True

        # 写入数据行
        for row in rows[1:]:
            ws_out.append([doc_name] + list(row))
            total_rows += 1

        print(f"  [OK] {doc_name}: {len(rows) - 1} 行")

    # 简单样式：表头加粗
    from openpyxl.styles import Font
    for cell in ws_out[1]:
        cell.font = Font(bold=True)

    wb_out.save(output_file)
    print(f"总计: {total_rows} 行, {ws_out.max_column} 列")


def main():
    parser = argparse.ArgumentParser(description="合并所有子表格为一个大表")
    parser.add_argument(
        "--input-dir",
        default=str(Path(__file__).resolve().parent / "output_zh"),
        help="包含子文件夹的根目录 (default: 脚本所在目录下的 output_zh)",
    )
    parser.add_argument(
        "--output",
        default=str(Path(__file__).resolve().parent / "merged_all_tables_zh.xlsx"),
        help="输出文件名 (default: 脚本所在目录下的 merged_all_tables_zh.xlsx)",
    )
    args = parser.parse_args()

    merge_tables(args.input_dir, args.output)


if __name__ == "__main__":
    main()
