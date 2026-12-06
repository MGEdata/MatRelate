# L2M3-WELD

L2M3-WELD is the welding adaptation of [L2M3](https://github.com/Yeonghun1675/L2M3) used as a comparison method. The adapted source and welding prompts are included in `upstream/llm_miner/` with the [upstream MIT license](upstream/LICENSE). This source snapshot preserves the local adaptation used for this benchmark. The upstream commit ID was not recorded.

## Run

From the repository root, use Python 3.12 or newer and install the benchmark requirements:

```powershell
python -m pip install -r benchmarks/l2m3_weld/requirements.txt
```

Put the corresponding benchmark papers in a folder as Elsevier XML files. For an offline check, parse one file and save its structured input:

```powershell
python -m benchmarks.l2m3_weld.batch_l2m3 --input ./weld_xml --output ./results/benchmarks --publisher elsevier --limit 1 --dry-run
```

To run extraction, set `DASHSCOPE_API_KEY` or `QWEN_API_KEY` in the environment or the code root's `.env`. The configured API receives document content. The archived 25-paper run used these settings:

```powershell
python -m benchmarks.l2m3_weld.batch_l2m3 --input ./weld_xml --output ./results/benchmarks --publisher elsevier --model qwen3.7-max --temperature 0 --thinking off --max-tokens 8192
```

The runner accepts a single XML file or a directory. Successful documents are skipped on later runs. Add `--overwrite` to rerun them and keep previous attempts.

## Outputs

Each document has its own run directory under `results/benchmarks/l2m3/`.

| File | Contents |
| --- | --- |
| `parsed.json` | Document elements produced by the upstream publisher parser |
| `result.json` | Full L2M3 journal and aggregated results |
| `benchmark_result.json` | Aggregated results in the published format, with `origin_data` removed |
| `calls.jsonl`, `stats.json` | API token usage, timing, and extraction status |

The published JSON files and scoring workbook are in the separate dataset under `benchmark/weld/L2M3weld/` and `benchmark/weld/l2m3weld_review.xlsx`. Use `benchmark_result.json` when comparing a new run against the archived outputs.

The welding adaptation retains L2M3's parsing, categorization, inclusion, extraction, and aggregation. The prompt and field changes are in `upstream/llm_miner/format/`, `synthesis/`, `text/`, and `table/property/`. Paper and table identifiers for the few-shot examples are listed in [table_example_sources.json](table_example_sources.json).
