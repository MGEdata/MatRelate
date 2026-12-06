"""Scenario-neutral CSV/Excel export of the current extraction models.

Each specimen stays one row. The final table expands every configured material
role into numbered field groups; nested parameters/compositions remain JSON cells.
"""
import csv
import json
from copy import deepcopy
from pathlib import Path

from matrelate.layered_models import (
    SkeletonItemHash, DynamicMaterialDimensionHashBase, DynamicSampleFactHashBase,
    DynamicDeepNestedResultBase,
    create_material_dimension_item_model, create_sample_fact_item_model,
    create_deep_result_item_model,
)
from matrelate.material_export import expand_material_columns
from matrelate.prompt_config import resolve_prompt_config

_TABLES = (
    ("skeleton", "skeleton_table.csv", "骨架表", SkeletonItemHash),
    ("material_dimensions", "material_dimension.csv", "材料实体", DynamicMaterialDimensionHashBase),
    ("sample_facts", "sample_facts.csv", "样品事实", DynamicSampleFactHashBase),
    ("final_result", "deep_results.csv", "深度结果", DynamicDeepNestedResultBase),
)


def _as_dict(item):
    return item.model_dump(mode="json") if hasattr(item, "model_dump") else dict(item)


def _table_data(result, field):
    rows = result.get(field, []) if isinstance(result, dict) else getattr(result, field, [])
    return [_as_dict(row) for row in (rows or [])]


def _collect_output_headers(rows, base_headers=()):
    """Fixed model fields followed by every dynamic goal field in encounter order."""
    return list(dict.fromkeys([*base_headers, *(key for row in rows for key in row)]))


def _row_for_headers(item, headers):
    row = _as_dict(item)
    return [
        json.dumps(row.get(key), ensure_ascii=False)
        if isinstance(row.get(key), (list, dict))
        else row.get(key)
        for key in headers
    ]


def _setting(result, name, override=None):
    if override is not None:
        return override
    return result.get(name) if isinstance(result, dict) else getattr(result, name, None)


def _export_tables(result, prompt_config=None, material_user_goal=None, material_direct_goal=None,
                   sample_user_goal=None, sample_direct_goal=None):
    config_value = _setting(result, "prompt_config", prompt_config)
    config = resolve_prompt_config(config_value) if config_value is not None else None
    material_goal = _setting(result, "material_user_goal", material_user_goal)
    material_direct = _setting(result, "material_direct_goal", material_direct_goal)
    sample_goal = _setting(result, "sample_user_goal", sample_user_goal)
    sample_direct = _setting(result, "sample_direct_goal", sample_direct_goal)
    material_model = create_material_dimension_item_model(
        material_goal, include_specimen_id=True, material_direct_goal=material_direct,
        prompt_config=config,
    )
    models = {
        "material_dimensions": material_model,
        "sample_facts": create_sample_fact_item_model(
            sample_goal, include_specimen_id=True, sample_direct_goal=sample_direct),
        "final_result": create_deep_result_item_model(sample_goal, sample_direct),
    }
    dimensions = _table_data(result, "material_dimensions")
    tables = []
    for field, filename, title, default_model in _TABLES:
        rows = _table_data(result, field)
        headers = _collect_output_headers(rows, models.get(field, default_model).model_fields)
        if field == "final_result":
            rows, material_headers = expand_material_columns(
                rows, dimensions, config.material_roles if config is not None else None,
                material_model.model_fields,
            )
            headers = list(dict.fromkeys([*headers, *material_headers]))
            # Keep identifiers for internal joins and normalized material tables,
            # but omit repeated bookkeeping from the reader-facing material cells.
            material_ids = {"entity_id", "specimen_id"}
            hidden = {key for key in material_headers if key.rsplit("__", 1)[-1] in material_ids}
            headers = [key for key in headers if key not in hidden]
            rows = deepcopy(rows)
            for row in rows:
                for key in hidden:
                    row.pop(key, None)
                for key in ("materials", "material_entities"):
                    if isinstance(row.get(key), list):
                        row[key] = [
                            {k: v for k, v in _as_dict(item).items() if k not in material_ids}
                            for item in row[key]
                        ]
        tables.append((filename, title, headers, rows))
    return tables


def export_to_csv(result, output_dir: str = "output", *, prompt_config=None,
                  material_user_goal=None, material_direct_goal=None,
                  sample_user_goal=None, sample_direct_goal=None):
    """Export all four tables using their real model fields, without scene aliases."""
    if result is None:
        return []
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    files = []
    for filename, _, headers, rows in _export_tables(
        result, prompt_config, material_user_goal, material_direct_goal, sample_user_goal, sample_direct_goal
    ):
        path = output_path / filename
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(headers)
            writer.writerows(_row_for_headers(row, headers) for row in rows)
        files.append(str(path))
    return files


def export_to_excel(result, output_file: str, *, prompt_config=None,
                    material_user_goal=None, material_direct_goal=None,
                    sample_user_goal=None, sample_direct_goal=None) -> str:
    """Export normalized sheets plus a role-expanded final sheet."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    tables = _export_tables(
        result, prompt_config, material_user_goal, material_direct_goal, sample_user_goal, sample_direct_goal
    )
    for index, (_, title, headers, rows) in enumerate(tables):
        sheet = workbook.active if index == 0 else workbook.create_sheet()
        sheet.title = title
        sheet.append(headers)
        for row in rows:
            sheet.append(_row_for_headers(row, headers))
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="4472C4")
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                # Source text is data, never an Excel formula.
                if isinstance(cell.value, str):
                    cell.data_type = "s"
                cell.alignment = Alignment(vertical="top", wrap_text=True)
        for column in sheet.columns:
            sheet.column_dimensions[column[0].column_letter].width = 26
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
    workbook.save(output_path)
    return str(output_path)


def process_all_deep_results(root_dir: str = "output_md", output_dir: str = None, use_excel: bool = True):
    """
    处理output_md目录下所有子目录中的deep_result文件夹中的result.json文件

    Args:
        root_dir: 根目录路径，默认为output_md
        output_dir: 输出目录，默认为每个子目录本身
        use_excel: 是否使用Excel格式输出（默认True），否则使用CSV
    """
    root_path = Path(root_dir)

    if not root_path.exists():
        print(f"根目录不存在: {root_dir}")
        return

    processed_count = 0
    error_count = 0

    for subdir in root_path.iterdir():
        if subdir.is_dir():
            deep_result_path = subdir / "05_deep_result" / "result.json"

            if deep_result_path.exists():
                try:
                    print(f"处理: {subdir.name}")

                    with open(deep_result_path, 'r', encoding='utf-8') as f:
                        result_data = json.load(f)

                    if output_dir:
                        output_path = Path(output_dir) / subdir.name
                        output_path.mkdir(parents=True, exist_ok=True)
                    else:
                        output_path = subdir

                    if use_excel:
                        # Export to Excel
                        excel_file = output_path / "extra_data.xlsx"
                        export_to_excel(result_data, str(excel_file))
                        print(f"  成功导出: {excel_file}")
                    else:
                        # Export to CSV
                        exported_files = export_to_csv(result_data, str(output_path))
                        print(f"  成功导出 {len(exported_files)} 个CSV文件")

                    processed_count += 1

                except Exception as e:
                    print(f"  处理失败: {e}")
                    import traceback
                    traceback.print_exc()
                    error_count += 1
            else:
                print(f"跳过: {subdir.name} (未找到result.json)")

    print(f"\n处理完成: 成功 {processed_count} 个, 失败 {error_count} 个")


if __name__ == "__main__":
    import sys
    import argparse

    parser = argparse.ArgumentParser(description='Export extraction results from result.json files to Excel/CSV')
    parser.add_argument('root_dir', nargs='?', default='output_test', help='Root directory containing subdirectories with result.json files (default: output_test)')
    parser.add_argument('output_dir', nargs='?', default=None, help='Output directory (default: same as input subdirectories)')
    parser.add_argument('--csv', action='store_true', help='Use CSV format instead of Excel')

    args = parser.parse_args()

    process_all_deep_results(args.root_dir, args.output_dir, use_excel=not args.csv)
