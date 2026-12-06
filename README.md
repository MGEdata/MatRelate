<p align="center">
  <img src="assets/matrelate-logo.png" alt="MatRelate logo" width="480">
</p>

# MatRelate

MatRelate is a Python library for extracting materials, processing, and test data from research papers. The built-in scenes cover batteries, polymer EMI shielding, perovskite solar cells, and welding. Extraction uses the configured model API, which receives document content.

<p align="center">
  <img src="assets/matrelate-workflow.png" alt="MatRelate technical workflow">
</p>

## Installation

Clone the repository and install MatRelate from local source. Use Python 3.12 or newer. Replace `GITHUB_CLONE_URL` with the URL from this repository's **Code** menu.

```sh
git clone "https://github.com/MGEdata/MatRelate.git" MatRelate
cd MatRelate
pip install .
```

## How to Use

### Extract data

`matrelate.extract()` uses Qwen by default. Set `QWEN_API_KEY` in the environment or in a `.env` file in your working directory. You can also configure the client in Python as shown below.

Save the following as a Python script, or run it in a notebook with MatRelate installed. `matrelate.extract()` supports all four built-in scenes. Choose the call that matches your paper.

```python
from matrelate import extract

battery = extract("papers/battery.xml", scene="battery", output_dir="results/cell")
emi = extract("papers/emi.xml", scene="emi", output_dir="results/emi")
perovskite = extract("papers/perovskite.xml", scene="perovskite", output_dir="results/perovskite")
weld = extract("papers/welding.xml", scene="weld", output_dir="results/welding")
```

Omit `output_dir` to return the workflow state without writing result files. Use `result.records` for the final records and `result.state` for the full workflow state, including any reported error. Pass `api_settings` and optional `node_api_overrides` to configure clients, or pass a LangChain-compatible `llm` or `node_llms` mapping to supply your own clients.

### Configure the model API

Install the `.[openai]` extra to configure Qwen, DeepSeek, or a custom OpenAI-compatible client this way. For Gemini, install `.[google]` and set `provider` to `google`. Pass a key directly as `api_key`, or use `api_key_env` to read a named key from the environment or the file passed as `dotenv_path`. An explicit key takes precedence.

```python
from matrelate import extract

result = extract(
    "papers/battery.xml",
    scene="battery",
    output_dir="results/cell",
    api_settings={
        "provider": "qwen",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen3.7-max",
        "api_key": "YOUR_QWEN_API_KEY",
        "temperature": 0.0,
        "max_tokens": 65536,
        "enable_thinking": True,
        "timeout": 180,
        "max_retries": 0,
        "trust_env": False,
    },
    node_api_overrides={"extract_fact_table": {"temperature": 0.1}},
)
```

See [examples/built_in_scenes.py](examples/built_in_scenes.py) for an editable version that also shows input paths, output directories, and the PDF page limit.

### Define a custom extraction scene

Use `scene="custom"` in the Python API to supply your own scene, material roles, and extraction targets. This example extracts substrate roughness at the material level and coating thickness at the specimen level.

```python
from matrelate import PromptConfig, extract

api_config = {
    "provider": "qwen",
    "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "model": "qwen3.7-max",
    "api_key": "YOUR_QWEN_API_KEY",
}

config = PromptConfig(
    scene="Protective coating fabrication and characterization",
    domain_definitions=(
        "Associate substrate roughness with the substrate and retain its reported "
        "processing stage. Associate coating thickness with the deposited coating."
    ),
    material_roles=[
        {
            "key": "substrate",
            "label": "Substrate",
            "description": "The material onto which the coating is applied.",
        },
        {
            "key": "coating_material",
            "label": "Coating material",
            "description": "The material deposited to form the protective coating.",
        },
    ],
)

result = extract(
    "papers/coating_paper.pdf",
    scene="custom",
    config=config,
    api_settings=api_config,
    material_user_goal=[
        {
            "key": "substrate_roughness",
            "label": "Substrate roughness",
            "description": "Reported substrate surface roughness, including the metric and unit.",
        },
    ],
    sample_user_goal=[
        {
            "key": "coating_thickness",
            "label": "Coating thickness",
            "description": "Measured thickness of the deposited coating, including its unit.",
        },
    ],
    output_dir="results/coating",
)
print(result.document_id, len(result.records))
```

Replace the input path, scene description, roles, and target lists with those for your study. Provide at least one target. Use `material_user_goal` for properties of individual materials and `sample_user_goal` for results measured on the specimen. These lists produce name, value, and unit columns for each target. Use `material_direct_goal` or `sample_direct_goal` when a description belongs in a single field.

See [examples/custom_scene.py](examples/custom_scene.py) for the full set of editable model, extraction, and few-shot settings.

### Extract a folder of papers

```python
from pathlib import Path

from matrelate import extract

for paper in sorted(Path("papers/battery").rglob("*.xml")):
    try:
        result = extract(paper, scene="battery", output_dir="results/cell")
    except FileExistsError:
        print(f"Skipped {paper.name}: output already exists.")
        continue
    if result.state.error_message:
        print(f"{paper.name}: {result.state.error_message}")
    else:
        print(result.document_id, len(result.records))
```

### Parse PDF files

Use `export_pdf()` to save text, detected tables, and embedded raster images from a PDF with a text layer. The function creates one output folder per PDF and returns the Markdown path.

```python
from matrelate import export_pdf

markdown_path = export_pdf("papers/paper.pdf", output_dir="parsed", max_pages=20)
print(markdown_path)  # parsed/paper/paper.md
```

```text
parsed/paper/
├── paper.md
└── images/                 # Created when the PDF contains extractable images
    └── page-001-image-001.png
```

The Markdown links to the exported images. For scanned PDFs, install an OCR tool such as [PaddleOCR](https://www.paddleocr.ai/) and use its Markdown output with `extract()`.

### Parse XML files

MatRelate parses Elsevier article XML and collects the title, abstract, body text, tables, and figure captions when present. The parser uses the DOI as the document identifier when available.

```python
from pathlib import Path

from matrelate.parser import load_document_input

source = Path("papers/paper.xml")
parsed = load_document_input(source)
if parsed is None:
    raise ValueError(f"No usable content in {source}")

document_id, text = parsed
markdown_path = source.with_suffix(".xml.md")
markdown_path.write_text(text, encoding="utf-8")
print(document_id, markdown_path)
```

This example saves the parsed content without starting data extraction. You can pass the original XML to `extract()` directly, or use the saved Markdown after reviewing it.

### Output files

The output folder is organized by document ID. `deep_results.csv` contains the final extraction, and additional CSV and JSON files expose the intermediate stages. Welding additionally exports `deep_results_with_base_metal_filler.xlsx`. The prompt templates and few-shot examples used by the built-in scenes ship with the library.

To reproduce the welding comparison, see the [L2M3-WELD benchmark guide](benchmarks/l2m3_weld/README.md).
