# WeldMiner 本地抽取代码

使用 Python 3.12，在解压目录打开 PowerShell，执行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item env.example .env
```

在 `.env` 中填写所选模型的 API 密钥。当前批量入口的默认模型配置使用 Qwen。换用其他模型时，可在电池入口修改各节点的模型提供方及型号。程序在本机读取论文并导出结果，模型抽取通过所配置的 API 完成。

| 场景 | 原文目录 | Python 入口 | 结果目录 |
|---|---|---|---|
| 电池 | `input/cell/` | `example_usage_battery.py` | `results/cell/` |
| 钙钛矿 | `input/perovskite/` | `example_usage_perovskite.py` | `results/perovskite/` |
| 聚合物 EMI | `input/emi/` | `example_usage_emi.py` | `results/emi/` |
| 焊接 | `input/welding/` | `example_usage_weld.py` | `results/welding/` |

例如，将电池论文放入 `input/cell/` 后运行：

```powershell
.\.venv\Scripts\python.exe example_usage_battery.py
```

钙钛矿和 EMI 入口支持 `--input-dir`、`--output-dir` 和 `--validate-only`。各场景的提示词与示例随包提供。批量程序按论文保存抽取结果，并将运行日志保存在场景结果目录下。

## 自定义场景

根目录的 `example_usage.py` 是通用模板。填写加工场景和材料或试样抽取目标后，将论文放入 `input/custom/`。可用 `--validate-only` 检查配置，用 `--input-dir` 和 `--output-dir` 指定其他目录。

```powershell
.\.venv\Scripts\python.exe example_usage.py --validate-only
.\.venv\Scripts\python.exe example_usage.py
```

电池、钙钛矿、EMI 和自定义场景的表格输出为 CSV。焊接场景另行导出母材与焊材汇总表 `deep_results_with_base_metal_filler.xlsx`。

焊接专用工作流和提示词位于 `welding/`。焊接与其他场景共用根目录的文档解析等工具；所有入口都从根目录的 `.env` 读取模型配置。
