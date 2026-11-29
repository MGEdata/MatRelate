"""Run the layered extraction workflow over supported document inputs."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from tqdm import tqdm
from langchain_community.chat_models import ChatTongyi
from .csv_exporter import export_to_csv
from env_utils import QWEN_API_KEY
from .export_with_base_material import export_to_excel_with_base_metal
from .layered_models import ExtractionWorkflowState
from .layered_workflow import create_layered_workflow
from log import setup_logging
from .parser import collect_input_files, describe_raw_input, load_document_input


INPUT_DIR = Path(__file__).resolve().parents[1] / "input/welding"
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "results/welding"
LOG_DIR = Path(__file__).resolve().parents[1] / "results/welding/log"
PDF_MAX_PAGES = 20
DEFAULT_TEMPERATURE = 0.1
NODE_TEMPERATURES = {
    "extract_skeleton": 0.2,
    "check_skeleton": 0,
    "extract_global_dim": 0.05,
    "extract_fact_table": 1,
}
MATERIAL_USER_GOAL = [
    "hardness",
    "tensile strength",
    "yield strength",
    "elongation",
    "Charpy impact test temperature",
    "impact energy",
]
MATERIAL_DIRECT_GOAL = [
    # Targets here are extracted as a single field instead of name/value/unit.
    # "material notes",
]
SAMPLE_USER_GOAL = [
    "hardness",
    "stretching rate",
    "tensile strength",
    "yield strength",
    "elongation",
    "Charpy impact test temperature",
    "impact energy",
]
SAMPLE_DIRECT_GOAL = [
    # Targets here are extracted as a single field instead of name/value/unit.
    # "microstructure",
]
log_context = setup_logging(LOG_DIR)
llm_logger = log_context.llm_logger

def create_qwen_llm(temperature: float):
    return ChatTongyi(
        model_name="qwen3-max",
        api_key=QWEN_API_KEY,
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        temperature=temperature,
        max_tokens=65536,
    )


def create_node_llms(node_temperatures: dict) -> dict:
    return {
        node_name: create_qwen_llm(temperature)
        for node_name, temperature in node_temperatures.items()
    }


def run_workflow_for_file(file_path: Path, base_output_dir: Path, node_llms: dict):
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

    llm_logger.info(
        f"\n{'#' * 60}\n"
        f"# NEW FILE: {file_path.name}\n"
        f"# Document ID: {document_id}\n"
        f"{'#' * 60}"
    )

    workflow = create_layered_workflow(node_llms=node_llms, json_output_dir=str(document_output_dir))
    result = workflow.invoke(
        ExtractionWorkflowState(
            raw_text=raw_input,
            material_user_goal=MATERIAL_USER_GOAL,
            material_direct_goal=MATERIAL_DIRECT_GOAL,
            sample_user_goal=SAMPLE_USER_GOAL,
            sample_direct_goal=SAMPLE_DIRECT_GOAL,
        )
    )
    if isinstance(result, dict):
        result = ExtractionWorkflowState(**result)

    print("\n" + "=" * 60)
    print("Workflow Execution Completed")
    print("=" * 60)

    if result.final_result:
        export_to_csv(result, output_dir=str(document_output_dir))
        base_material_table = document_output_dir / "deep_results_with_base_metal_filler.xlsx"
        export_to_excel_with_base_metal(
            result.final_result,
            result.material_dimensions,
            str(base_material_table),
            material_user_goal=MATERIAL_USER_GOAL,
            material_direct_goal=MATERIAL_DIRECT_GOAL,
        )
        print(f"CSV files exported to: {document_output_dir}")
        print(f"Deep Results with Base/Filler Table: {base_material_table}")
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
    node_temperatures = dict(NODE_TEMPERATURES)
    node_llms = create_node_llms(node_temperatures)

    print(f"Run log saved to: {log_context.run_log_file}")
    print(f"LLM call log saved to: {log_context.llm_log_file}")
    print(f"Node temperatures: {node_temperatures}")
    print(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    try:
        temp_workflow = create_layered_workflow(node_llms=node_llms, json_output_dir=str(OUTPUT_DIR))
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
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"\nRun log saved to: {log_context.run_log_file}")
    print(f"LLM call log saved to: {log_context.llm_log_file}")
    print(f"End time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    main()
