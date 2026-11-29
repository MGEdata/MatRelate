"""Run the layered extraction workflow over supported document inputs."""

from __future__ import annotations

import os
import json
from datetime import datetime
from pathlib import Path

from tqdm import tqdm
from csv_exporter import export_to_csv
from env_utils import QWEN_API_KEY
from layered_models import ExtractionWorkflowState
from prompt_config import PromptConfig
from prompts.rendering import validate_prompt_assets
from layered_workflow import create_layered_workflow
from llm_utils import (
    get_token_usage_stats,
    reset_token_usage_stats,
    set_token_usage_document,
)
from log import setup_logging
from parser import collect_input_files, describe_raw_input, load_document_input

INPUT_DIR = Path(__file__).resolve().parent / "input/cell"
OUTPUT_DIR = Path(__file__).resolve().parent / "results/cell"
LOG_DIR = Path(__file__).resolve().parent / "results/cell/log"
PDF_MAX_PAGES = 20
DEFAULT_TEMPERATURE = 0.0
DEFAULT_PROVIDER = "qwen"
QWEN_MODEL = "qwen3.7-max"
DEEPSEEK_MODEL = "deepseek-v4-flash"
GOOGLE_MODEL = "gemini-3.5-flash"
NODE_TEMPERATURES = {
    "extract_skeleton": 0,
    "check_skeleton": 0,
    "extract_global_dim": 0,
    "extract_fact_table": 0,
}
NODE_PROVIDERS = {
    # Supported values: "qwen", "deepseek", "google".
    # You can mix providers by node if needed.
    "extract_skeleton": DEFAULT_PROVIDER,
    "check_skeleton": DEFAULT_PROVIDER,
    "extract_global_dim": DEFAULT_PROVIDER,
    "extract_fact_table": DEFAULT_PROVIDER,
}
DEFAULT_ENABLE_REASONING = True
DISABLE_PROXY = True
PROXY_ENV_VARS = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
)
NODE_REASONING_MODES = {
    # Set per-node native reasoning mode here.
    # True  = enable model-native reasoning/thinking if the provider supports it.
    # False = disable model-native reasoning/thinking.
    "extract_skeleton": True,
    "check_skeleton": True,
    "extract_global_dim": True,
    "extract_fact_table": True,
}

# Controls whether Step 1's explicit <think> content is supplied to the two
# sub-stages in Step 1.5. Set both to False for the no-skeleton-COT ablation.
PASS_SKELETON_COT_TO_INSPECTOR = True
PASS_SKELETON_COT_TO_CORRECTOR = True

# ==================== Editable extraction scenario (English) ====================
# Prompt text and Python entry points are fixed at prompts/{en,zh}.
# Select only a few-shot folder directly under prompts; no prompt-directory override.
EXAMPLE_FOLDER = "cathode AND fabricat AND batter"
MATERIAL_PROCESS_SCENE = "fabrication of assembled battery devices"
MATERIAL_ROLES = [
    {"key": "cathode_material", "label": "Cathode material",
     "description": "The cathode active material or composite system explicitly used in the reported cell. Preserve reported active phases, hosts or coatings, formulation components and fabrication steps in the available composition and processing fields. Do not infer a cathode assignment from the material name alone."},
    {"key": "anode_material", "label": "Anode material",
     "description": "The anode material or composite system explicitly used in the reported cell, including metal foils, modified metal electrodes and intercalation materials. Preserve reported modifications and fabrication steps. For symmetric or asymmetric test cells, retain the source's electrode identities and working/counter-electrode descriptions; do not invent positive/negative assignments."},
    {"key": "electrolyte", "label": "Electrolyte",
     "description": "The electrolyte system explicitly used in the reported cell, including salts, solvents, functional additives, gels or solid electrolytes. Preserve reported concentrations, ratios and preparation steps as one associated formulation. Do not transfer electrolyte formulations between cell configurations without source evidence."},
    {"key": "separator_or_interlayer", "label": "Separator / functional interlayer",
     "description": "The separator or functional interlayer explicitly used in the reported cell. Prioritize reported coatings, modifiers and fabrication steps for functionalized separators or interlayers; retain the stated identity of conventional separators without inventing composition or processing details."},
]
DOMAIN_DEFINITIONS = (
    "C-rate result coverage: When the source establishes the individual C-rates and their result associations, create separate skeleton records for those conditions, keeping the original specimen label shared across records and preserving return-to-rate stages. When the source reports a rate range together with an ordered numerical result series but does not establish every point-to-rate association, retain the complete rate-test program in one skeleton record. Preserve the reported range and sequence order, and identify the unresolved point-to-rate mapping. Downstream extraction must retain every reported result in that series, not just the range endpoints; use sequence-position labels when individual rates are unavailable. These are sequential test results, not parallel repeats. Do not also duplicate the same results in endpoint-only records. For results with incompletely reported conditions, retain all known context, such as loading, treatment state, direction and cycle stage, and identify specifically which condition is unreported. An unreported condition is not a wildcard: it does not permit assigning that result to a particular rate or importing results from other known conditions. Extract all configured metrics supported within each retained test context."
)
#  (
#     # "Assign material roles according to the current processing step, not solely by material name. "
#     # "The materials list covers cathode-fabrication inputs; record counter electrodes, electrolytes, "
#     # "separators and cell architectures as test configuration. Store the process that produced an "
#     # "input material's initial state in its material entity, and downstream electrode fabrication "
#     # "in the specimen; do not conflate these histories. Distinguish formulations, heat treatments, "
#     # "test methods, electrolyte systems, C-rates/current densities, temperatures and cycling stages; "
#     # "retain parallel values for the same condition within one entry. Always identify the capacity "
#     # "normalization basis: cathode active-material mass, sulfur mass, zinc mass, total active mass "
#     # "of both electrodes, or area. Distinguish first-cycle, rate-sequence and specified-cycle results; "
#     # "do not mix half-cells, Cu-S evaluation cells, Zn-S full cells, or liquid/quasi-solid-state cells. "
#     # "Do not infer unreported times, ratios, loadings, current-collector assignments, temperatures "
#     # "or test standards. If supporting information is cited but absent from the supplied input, "
#     # "use only data explicitly reported in the available text."
# )
PROMPT_CONFIG = PromptConfig(
    scene=MATERIAL_PROCESS_SCENE,
    material_roles=MATERIAL_ROLES,
    domain_definitions=DOMAIN_DEFINITIONS,
    examples_dir=EXAMPLE_FOLDER,
)
MATERIAL_USER_GOAL = [
    {"key": "ionic_conductivity", "label": "Ionic conductivity",
     "description": "Electrical conductivity arising from ion transport in a material or electrolyte, typically expressed in S/cm or S/m."},
    {"key": "electronic_conductivity", "label": "Electronic conductivity",
     "description": "Electrical conductivity arising from electron or hole transport in a material, typically expressed in S/cm or S/m."},
    {"key": "ion_transference_number", "label": "Ion transference number",
     "description": "Dimensionless fraction of the total ionic current carried by a specified ionic species in an electrolyte."},
    {"key": "ion_diffusion_coefficient", "label": "Ion diffusion coefficient",
     "description": "Coefficient describing the diffusion rate of a specified ionic species in a material, typically expressed in cm2/s or m2/s."},
    {"key": "ionic_conduction_activation_energy", "label": "Ionic conduction activation energy",
     "description": "Activation energy characterizing the temperature dependence of ionic conductivity, commonly expressed in eV or kJ/mol."},
    {"key": "specific_surface_area", "label": "Specific surface area",
     "description": "Surface area per unit mass of a material, commonly characterized by gas adsorption methods such as BET and expressed in m2/g."},
    {"key": "porosity", "label": "Porosity",
     "description": "Ratio of pore volume to the total bulk volume of a material or membrane, expressed as a fraction or percentage."},
]
MATERIAL_DIRECT_GOAL = []
# Cell performance and its C-rate condition; material characterization does not create cell skeletons.
SAMPLE_USER_GOAL = [
    {"key": "specific_capacity", "label": "Specific capacity",
     "description": "Charge transferred during charging or discharging per unit reference mass, typically expressed in mAh/g."},
    {"key": "capacity_retention", "label": "Capacity retention",
     "description": "Capacity at a specified cycle or time divided by a reference capacity, expressed as a fraction or percentage."},
    {"key": "coulombic_efficiency", "label": "Coulombic efficiency",
     "description": "Ratio of recovered charge to supplied charge for the corresponding electrochemical cycle, expressed as a fraction or percentage."},
    {"key": "specific_energy", "label": "Specific energy",
     "description": "Electrical energy per unit reference mass, such as active-material, electrode or complete-cell mass, typically expressed in Wh/kg."},
    {"key": "energy_density", "label": "Volumetric energy density",
     "description": "Electrical energy per unit reference volume, typically expressed in Wh/L or Wh/cm3."},
    {"key": "energy_efficiency", "label": "Energy efficiency",
     "description": "Ratio of discharge energy to charge energy for the corresponding cell cycle, expressed as a fraction or percentage."},
]

# Optional direct-text targets are disabled; requested quantities use name/value/unit.
SAMPLE_DIRECT_GOAL = []


def disable_proxy_env() -> None:
    removed_vars = []
    for var_name in PROXY_ENV_VARS:
        if var_name in os.environ:
            os.environ.pop(var_name, None)
            removed_vars.append(var_name)

    os.environ["NO_PROXY"] = "*"
    os.environ["no_proxy"] = "*"
    if removed_vars:
        print(f"Disabled proxy environment variables: {', '.join(removed_vars)}")
    else:
        print("Proxy environment variables already disabled.")


log_context = None
llm_logger = None
TOKEN_USAGE_FILE = None


def initialize_logging() -> None:
    """Initialize after a scene-specific entry point has selected its log directory."""
    global log_context, llm_logger, TOKEN_USAGE_FILE
    if log_context is None:
        log_context = setup_logging(LOG_DIR)
        llm_logger = log_context.llm_logger
        TOKEN_USAGE_FILE = LOG_DIR / log_context.llm_log_file.name.replace("llm_calls_", "token_usage_").replace(".log", ".json")


def save_token_usage_report() -> None:
    initialize_logging()
    TOKEN_USAGE_FILE.write_text(
        json.dumps(get_token_usage_stats(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def print_token_usage(label: str, usage: dict) -> None:
    print(
        f"[Token Usage] {label}: calls={usage.get('calls', 0)}, "
        f"input={usage.get('input_tokens', 0)}, "
        f"output={usage.get('output_tokens', 0)}, "
        f"total={usage.get('total_tokens', 0)}, "
        f"unavailable_calls={usage.get('usage_unavailable_calls', 0)}"
    )

def create_qwen_llm(temperature: float, enable_reasoning: bool = DEFAULT_ENABLE_REASONING):
    from langchain_community.chat_models import ChatTongyi

    return ChatTongyi(
        model_name=QWEN_MODEL,
        api_key=QWEN_API_KEY,
        model_kwargs={
            # ChatTongyi forwards provider-specific generation parameters from
            # model_kwargs to DashScope. Passing these as top-level fields or
            # inside extra_body causes this adapter version to discard them.
            "temperature": temperature,
            "max_tokens": 65536,
            "enable_thinking": enable_reasoning,
        },
    )


def create_deepseek_llm(temperature: float, enable_reasoning: bool = DEFAULT_ENABLE_REASONING):
    from langchain_deepseek import ChatDeepSeek

    return ChatDeepSeek(
        model_name=DEEPSEEK_MODEL,
        api_key=os.environ["DEEPSEEK_API_KEY"],
        base_url="https://api.deepseek.com",
        temperature=temperature,
        max_tokens=65536,
        extra_body={"thinking": {"type": "enabled" if enable_reasoning else "disabled"}},
    )


def create_google_llm(temperature: float, enable_reasoning: bool = DEFAULT_ENABLE_REASONING):
    from langchain_google_genai import ChatGoogleGenerativeAI

    if enable_reasoning:
        print(
            "[WARN] Google native reasoning is not configured in this script; "
            "creating Google LLM without a reasoning extra_body."
        )
    return ChatGoogleGenerativeAI(
        model=GOOGLE_MODEL,
        api_key=os.environ["GOOGLE_API_KEY"],
        temperature=temperature,
        max_tokens=65536,
    )


def create_llm(provider: str, temperature: float, enable_reasoning: bool = DEFAULT_ENABLE_REASONING):
    provider = provider.lower()
    if provider == "qwen":
        return create_qwen_llm(temperature, enable_reasoning=enable_reasoning)
    if provider == "deepseek":
        return create_deepseek_llm(temperature, enable_reasoning=enable_reasoning)
    if provider == "google":
        return create_google_llm(temperature, enable_reasoning=enable_reasoning)
    raise ValueError(f"Unsupported provider: {provider}")


def create_node_llms(
    node_temperatures: dict,
    node_reasoning_modes: dict,
    node_providers: dict,
) -> dict:
    node_llms = {}
    for node_name, temperature in node_temperatures.items():
        provider = node_providers.get(node_name, DEFAULT_PROVIDER)
        enable_reasoning = node_reasoning_modes.get(node_name, DEFAULT_ENABLE_REASONING)
        node_llms[node_name] = create_llm(
            provider,
            temperature,
            enable_reasoning=enable_reasoning,
        )
    return node_llms


def run_workflow_for_file(file_path: Path, base_output_dir: Path, node_llms: dict):
    initialize_logging()
    loaded = load_document_input(file_path, max_pdf_pages=PDF_MAX_PAGES)
    if loaded is None:
        print(f"Skipped {file_path.name}: input parsing produced no usable content.")
        return

    document_id, raw_input = loaded
    document_output_dir = base_output_dir / document_id

    if document_output_dir.exists():
        print(f"Skipped {file_path.name}: output folder already exists ({document_output_dir.name}).")
        return

    print(f"\n{'=' * 60}")
    print(f"Processing: {file_path.name}")
    print(f"Output folder: {document_output_dir.name}")
    print(f"Loaded input as: {describe_raw_input(raw_input)}")
    print(f"{'=' * 60}")

    if DISABLE_PROXY:
        disable_proxy_env()

    llm_logger.info(
        f"\n{'#' * 60}\n"
        f"# NEW FILE: {file_path.name}\n"
        f"# Document ID: {document_id}\n"
        "# LLM entries are tagged with Stage; native reasoning is logged only "
        "when returned by the provider/adapter.\n"
        f"{'#' * 60}"
    )

    workflow = create_layered_workflow(
        node_llms=node_llms,
        json_output_dir=str(document_output_dir),
        pass_skeleton_cot_to_inspector=PASS_SKELETON_COT_TO_INSPECTOR,
        pass_skeleton_cot_to_corrector=PASS_SKELETON_COT_TO_CORRECTOR,
    )
    set_token_usage_document(document_id)
    try:
        result = workflow.invoke(
            ExtractionWorkflowState(
                raw_text=raw_input,
                prompt_config=PROMPT_CONFIG,
                material_user_goal=MATERIAL_USER_GOAL,
                material_direct_goal=MATERIAL_DIRECT_GOAL,
                sample_user_goal=SAMPLE_USER_GOAL,
                sample_direct_goal=SAMPLE_DIRECT_GOAL,
            )
        )
    finally:
        set_token_usage_document(None)
        stats = get_token_usage_stats()
        document_usage = stats["by_document"].get(document_id, {})
        print_token_usage(f"Document {document_id}", document_usage)
        save_token_usage_report()
    if isinstance(result, dict):
        result = ExtractionWorkflowState(**result)

    print("\n" + "=" * 60)
    print("Workflow Execution Completed")
    print("=" * 60)

    if result.final_result:
        export_to_csv(
            result, output_dir=str(document_output_dir), prompt_config=PROMPT_CONFIG,
            material_user_goal=MATERIAL_USER_GOAL, material_direct_goal=MATERIAL_DIRECT_GOAL,
            sample_user_goal=SAMPLE_USER_GOAL, sample_direct_goal=SAMPLE_DIRECT_GOAL,
        )
        print(f"CSV files exported to: {document_output_dir}")
        print(f"Skeleton Table - Sample Count: {len(result.skeleton)}")
        print(f"Material Dimension - Count: {len(result.material_dimensions)}")
        print(f"Sample Facts - Sample Count: {len(result.sample_facts)}")
        print(f"Deep Results - Record Count: {len(result.final_result)}")
        return

    error_msg = result.error_message if hasattr(result, "error_message") else None
    if error_msg:
        print(f"Execution Failed: {error_msg}")
    elif len(result.skeleton) == 0:
        print(
            "Execution finished with empty skeleton. "
            "LLM likely returned an empty sample list in step 1."
        )
    else:
        print("Execution finished without final_result and without explicit error.")


def main():
    validate_prompt_assets(PROMPT_CONFIG, SAMPLE_USER_GOAL, SAMPLE_DIRECT_GOAL,
                           MATERIAL_USER_GOAL, MATERIAL_DIRECT_GOAL)
    initialize_logging()
    if DISABLE_PROXY:
        disable_proxy_env()

    reset_token_usage_stats()
    node_temperatures = dict(NODE_TEMPERATURES)
    node_reasoning_modes = dict(NODE_REASONING_MODES)
    node_providers = dict(NODE_PROVIDERS)
    node_llms = create_node_llms(node_temperatures, node_reasoning_modes, node_providers)

    print(f"Run log saved to: {log_context.run_log_file}")
    print(f"LLM call log saved to: {log_context.llm_log_file}")
    print(f"Token usage report saved to: {TOKEN_USAGE_FILE}")
    print(f"Node providers: {node_providers}")
    print(f"Node temperatures: {node_temperatures}")
    print(f"Node reasoning modes: {node_reasoning_modes}")
    print(f"Pass skeleton COT to Inspector: {PASS_SKELETON_COT_TO_INSPECTOR}")
    print(f"Pass skeleton COT to Corrector: {PASS_SKELETON_COT_TO_CORRECTOR}")
    print(f"Disable proxy: {DISABLE_PROXY}")
    print(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    try:
        temp_workflow = create_layered_workflow(
            node_llms=node_llms,
            json_output_dir=str(OUTPUT_DIR),
            pass_skeleton_cot_to_inspector=PASS_SKELETON_COT_TO_INSPECTOR,
            pass_skeleton_cot_to_corrector=PASS_SKELETON_COT_TO_CORRECTOR,
        )
        png_data = temp_workflow.get_graph().draw_mermaid_png()
        workflow_diagram = Path("workflow_diagram.png")
        workflow_diagram.write_bytes(png_data)
        print(f"Workflow diagram saved to {workflow_diagram}")
    except Exception as e:
        print(f"Cannot generate workflow diagram: {e}")

    input_files = collect_input_files(INPUT_DIR)
    print(f"Found {len(input_files)} supported files in {INPUT_DIR}")

    for file_path in tqdm(input_files, desc="Processing files"):
        run_workflow_for_file(file_path, OUTPUT_DIR, node_llms)

    print(f"\n{'=' * 60}")
    print("All files processed.")
    print_token_usage("Entire run", get_token_usage_stats()["total"])
    save_token_usage_report()
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"\nRun log saved to: {log_context.run_log_file}")
    print(f"LLM call log saved to: {log_context.llm_log_file}")
    print(f"Token usage report saved to: {TOKEN_USAGE_FILE}")
    print(f"End time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    main()
