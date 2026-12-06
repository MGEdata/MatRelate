"""Call any of the four built-in MatRelate scenes directly from Python."""

from pathlib import Path

from matrelate import extract, validate_scene

SCENE = "battery"  # battery, emi, perovskite, or weld
INPUT_FILES = {
    "battery": Path("papers/battery.xml"),
    "emi": Path("papers/emi.xml"),
    "perovskite": Path("papers/perovskite.xml"),
    "weld": Path("papers/welding.xml"),
}
OUTPUT_DIRS = {
    "battery": Path("results/cell"),
    "emi": Path("results/emi"),
    "perovskite": Path("results/perovskite"),
    "weld": Path("results/welding"),
}
MAX_PDF_PAGES = 20
VALIDATE_ONLY = False

# Use the selected provider's defaults, or set API_SETTINGS to configure a client.
PROVIDER = "qwen"
API_SETTINGS = None
# API_SETTINGS = {
#     "provider": "qwen",
#     "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
#     "model": "qwen3.7-max",
#     "api_key": None,  # Set a key here to override the environment or .env.
#     "api_key_env": "QWEN_API_KEY",
#     "temperature": 0.0,
#     "max_tokens": 65536,
#     "enable_thinking": True,
#     "timeout": 180,
#     "max_retries": 0,
#     "trust_env": False,
# }
# These settings apply when API_SETTINGS is provided.
DOTENV_FILE = Path(".env")
NODE_API_OVERRIDES = {}
# NODE_API_OVERRIDES = {"extract_fact_table": {"temperature": 0.1}}

if __name__ == "__main__":
    if VALIDATE_ONLY:
        validate_scene(SCENE)
        print(f"Validated {SCENE} prompt configuration.")
    else:
        result = extract(
            INPUT_FILES[SCENE],
            scene=SCENE,
            output_dir=OUTPUT_DIRS[SCENE],
            max_pdf_pages=MAX_PDF_PAGES,
            provider=PROVIDER,
            api_settings=API_SETTINGS,
            node_api_overrides=NODE_API_OVERRIDES,
            dotenv_path=DOTENV_FILE,
        )
        if result.state.error_message:
            raise SystemExit(result.state.error_message)
        print(f"{result.document_id}: {len(result.records)} records")
        print(f"Output directory: {result.output_dir}")
