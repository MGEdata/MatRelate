"""Run an editable protective-coating extraction configuration."""

from pathlib import Path

from matrelate import PromptConfig, extract, validate_config

# Model/API settings. Set the named key in the environment or DOTENV_FILE.
# Providers: qwen, deepseek, google, custom (OpenAI-compatible endpoint).
DOTENV_FILE = Path(".env")
API_SETTINGS = {
    "provider": "qwen",
    "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "model": "qwen3.7-max",
    "api_key": None,  # Set a key here to override the environment or .env.
    "api_key_env": "QWEN_API_KEY",
    "temperature": 0.0,
    "max_tokens": 65536,
    "enable_thinking": True,  # Qwen and DeepSeek only.
    "timeout": 180,
    "max_retries": 0,
    "trust_env": False,  # Set True to use proxy settings from the environment.
}
# Optional overrides for extract_skeleton, check_skeleton, extract_global_dim,
# or extract_fact_table. Omitted settings inherit from API_SETTINGS.
NODE_API_OVERRIDES = {
    # "extract_fact_table": {"temperature": 0.1, "max_tokens": 8192},
}

# Set the input paper path before running the example.
INPUT_FILE = Path("papers/coating_paper.pdf")
# Set True to check the prompt and target configuration without model calls.
VALIDATE_ONLY = False
# None leaves the corresponding option unlimited (PDF) or in memory (output).
MAX_PDF_PAGES = 20
OUTPUT_DIR = Path("results/coating")

# Extraction scope and material roles.
MATERIAL_PROCESS_SCENE = "protective coating fabrication and characterization"
MATERIAL_ROLES = [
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
]
DOMAIN_DEFINITIONS = (
    "Associate substrate roughness with the substrate at its reported stage. "
    "Associate coating thickness with the deposited coating."
)
EXAMPLE_FOLDER = None

# For each stage: None inherits EXAMPLE_FOLDER; [] disables examples;
# a list inserts inline examples for that stage.
SKELETON_EXAMPLES = None
MATERIAL_EXAMPLES = None
SAMPLE_EXAMPLES = None

# Quantitative goals produce name, value, and unit columns.
# Direct goals produce one column per field. Use [] to disable a group.
MATERIAL_USER_GOAL = [
    {
        "key": "substrate_roughness",
        "label": "Substrate roughness",
        "description": "Reported substrate roughness, including the metric and unit.",
    },
]
MATERIAL_DIRECT_GOAL = []  # For example, a description of the substrate surface state.
SAMPLE_USER_GOAL = [
    {
        "key": "coating_thickness",
        "label": "Coating thickness",
        "description": "Measured thickness of the deposited coating, including its unit.",
    },
]
SAMPLE_DIRECT_GOAL = [
    {
        "key": "coating_structure",
        "label": "Coating structure",
        "description": "Reported coating morphology and layer arrangement.",
    },
]


if __name__ == "__main__":
    config = PromptConfig(
        scene=MATERIAL_PROCESS_SCENE,
        material_roles=MATERIAL_ROLES,
        domain_definitions=DOMAIN_DEFINITIONS,
        examples_dir=EXAMPLE_FOLDER,
        skeleton_examples=SKELETON_EXAMPLES,
        material_examples=MATERIAL_EXAMPLES,
        sample_examples=SAMPLE_EXAMPLES,
    )
    targets = {
        "material_user_goal": MATERIAL_USER_GOAL,
        "material_direct_goal": MATERIAL_DIRECT_GOAL,
        "sample_user_goal": SAMPLE_USER_GOAL,
        "sample_direct_goal": SAMPLE_DIRECT_GOAL,
    }

    if VALIDATE_ONLY:
        validate_config(config, **targets)
        print(f"Validated: {config.scene}")
    else:
        result = extract(
            INPUT_FILE,
            scene="custom",
            config=config,
            output_dir=OUTPUT_DIR,
            max_pdf_pages=MAX_PDF_PAGES,
            api_settings=API_SETTINGS,
            node_api_overrides=NODE_API_OVERRIDES,
            dotenv_path=DOTENV_FILE,
            **targets,
        )
        if result.state.error_message:
            raise SystemExit(result.state.error_message)
        print(f"{result.document_id}: {len(result.records)} records")
        if result.output_dir is not None:
            print(f"Output directory: {result.output_dir}")
            if result.records:
                print(f"Final table: {result.output_dir / 'deep_results.csv'}")
