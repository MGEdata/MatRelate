"""Preset loading and document extraction."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
import runpy
from threading import Lock
from typing import Any

from . import parser as shared_parser
from ._providers import NODES, create_configured_model, create_node_models
from .prompt_config import PromptConfig

SCENE_DIRECTORIES = {
    "battery": "cell",
    "emi": "emi",
    "perovskite": "perovskite",
    "weld": "welding",
}
EXAMPLE_DIRECTORIES = {
    "emi": "polymer AND fabricat AND EMI shielding",
    "perovskite": "perovskite AND fabricat AND solar cell",
}
# The existing workflow modules use process-level state for stage-file writes.
_RUN_LOCK = Lock()


@dataclass(frozen=True)
class ExtractionResult:
    """One document's workflow state and its optional on-disk output location."""

    document_id: str
    state: Any
    output_dir: Path | None

    @property
    def records(self):
        """Extracted final records. Empty if the workflow found none."""
        return self.state.final_result or []


def _preset(scene):
    if scene == "battery":
        from . import _battery
        return vars(_battery)
    if scene == "weld":
        from .welding import _settings
        return vars(_settings)
    if scene in EXAMPLE_DIRECTORIES:
        path = Path(__file__).resolve().parent / "prompts" / EXAMPLE_DIRECTORIES[scene] / "example_config.py"
        return runpy.run_path(str(path))
    raise ValueError(f"Unknown scene: {scene!r}. Choose one of {', '.join(SCENE_DIRECTORIES)} or 'custom'.")


def _targets(settings):
    return {
        "material_user_goal": settings["MATERIAL_USER_GOAL"],
        "material_direct_goal": settings["MATERIAL_DIRECT_GOAL"],
        "sample_user_goal": settings["SAMPLE_USER_GOAL"],
        "sample_direct_goal": settings["SAMPLE_DIRECT_GOAL"],
    }


def validate_config(
    config: PromptConfig,
    *,
    material_user_goal: Sequence | None = None,
    material_direct_goal: Sequence | None = None,
    sample_user_goal: Sequence | None = None,
    sample_direct_goal: Sequence | None = None,
) -> None:
    """Check a prompt configuration and target fields without calling a model."""
    from .prompts.rendering import validate_prompt_assets

    validate_prompt_assets(
        config, sample_user_goal, sample_direct_goal, material_user_goal, material_direct_goal,
    )


def validate_scene(scene: str) -> None:
    """Check a built-in scene's prompt configuration without model calls."""
    settings = _preset(scene)
    if scene == "weld":
        from .welding.prompts import get_skeleton_prompt

        for language in ("en", "zh"):
            get_skeleton_prompt(
                "welding configuration check", lang=language,
                sample_user_goal=settings["SAMPLE_USER_GOAL"],
                sample_direct_goal=settings["SAMPLE_DIRECT_GOAL"],
            )
    else:
        validate_config(settings["PROMPT_CONFIG"], **_targets(settings))


def extract(
    path: str | Path,
    *,
    scene: str,
    output_dir: str | Path | None = None,
    provider: str = "qwen",
    llm: Any = None,
    node_llms: Mapping[str, Any] | None = None,
    api_settings: Mapping[str, Any] | None = None,
    node_api_overrides: Mapping[str, Mapping[str, Any]] | None = None,
    dotenv_path: str | Path = ".env",
    max_pdf_pages: int | None = 20,
    config: PromptConfig | None = None,
    material_user_goal: Sequence | None = None,
    material_direct_goal: Sequence | None = None,
    sample_user_goal: Sequence | None = None,
    sample_direct_goal: Sequence | None = None,
) -> ExtractionResult:
    """Extract one supported document. An output directory enables stage and table exports.

    Pass api_settings and optional node_api_overrides to configure the clients,
    or pass a LangChain-compatible llm or node_llms to supply your own clients.
    api_settings may contain api_key directly or api_key_env for local key lookup.
    For a custom scene, supply config and at least one target list.
    """
    if node_api_overrides and api_settings is None:
        raise ValueError("node_api_overrides requires api_settings.")
    if api_settings is not None and (llm is not None or node_llms is not None):
        raise ValueError("Choose api_settings or supply your own llm/node_llms.")
    overrides = node_api_overrides or {}
    unknown_nodes = set(overrides) - set(NODES)
    if unknown_nodes:
        raise ValueError(f"Unknown workflow nodes: {', '.join(sorted(unknown_nodes))}")

    document = Path(path).resolve(strict=True)
    if not document.is_file():
        raise ValueError(f"Input must be a document file: {document}")

    custom_targets = {
        "material_user_goal": material_user_goal, "material_direct_goal": material_direct_goal,
        "sample_user_goal": sample_user_goal, "sample_direct_goal": sample_direct_goal,
    }
    if scene == "custom":
        if config is None or not any(custom_targets.values()):
            raise ValueError("A custom scene needs a PromptConfig and at least one extraction target.")
        targets = {name: list(values or ()) for name, values in custom_targets.items()}
    else:
        if config is not None or any(values is not None for values in custom_targets.values()):
            raise ValueError("Use scene='custom' to set prompt configuration and targets.")
        settings = _preset(scene)
        config = settings.get("PROMPT_CONFIG")
        targets = _targets(settings)

    if scene == "weld":
        from .welding import layered_workflow as workflow, parser
        from .welding.csv_exporter import export_to_csv
        from .welding.export_with_base_material import export_to_excel_with_base_metal

        workflow_settings = {}
    else:
        from . import layered_workflow as workflow
        from .csv_exporter import export_to_csv

        parser = shared_parser
        validate_config(config, **targets)
        workflow_settings = {
            "pass_skeleton_cot_to_inspector": True,
            "pass_skeleton_cot_to_corrector": True,
        }

    loaded = parser.load_document_input(document, max_pdf_pages=max_pdf_pages)
    if loaded is None:
        raise ValueError(f"No usable content could be parsed from {document}")
    document_id, raw_input = loaded
    destination = Path(output_dir).resolve() / document_id if output_dir is not None else None
    models = dict(node_llms) if node_llms is not None else None
    if api_settings is not None:
        models = {
            node: create_configured_model(**{**api_settings, **options}, dotenv_path=dotenv_path)
            for node, options in overrides.items()
        }
        if len(models) < len(NODES):
            llm = create_configured_model(**api_settings, dotenv_path=dotenv_path)
    elif llm is None and models is None:
        models = create_node_models(provider, welding=scene == "weld")
    state_options = dict(targets)
    if scene != "weld":
        state_options["prompt_config"] = config

    with _RUN_LOCK:
        if destination is not None and destination.exists():
            raise FileExistsError(f"Document output already exists: {destination}")
        workflow.set_json_output_dir(None)
        try:
            graph = workflow.create_layered_workflow(
                llm=llm, node_llms=models, json_output_dir=str(destination) if destination else None, **workflow_settings,
            )
            state = graph.invoke(workflow.ExtractionWorkflowState(raw_text=raw_input, **state_options))
            if isinstance(state, dict):
                state = workflow.ExtractionWorkflowState(**state)
        finally:
            workflow.set_json_output_dir(None)

    if destination is not None and state.final_result:
        if scene == "weld":
            export_to_csv(state, output_dir=str(destination))
            export_to_excel_with_base_metal(
                state.final_result, state.material_dimensions, str(destination / "deep_results_with_base_metal_filler.xlsx"),
                material_user_goal=targets["material_user_goal"], material_direct_goal=targets["material_direct_goal"],
            )
        else:
            export_to_csv(state, output_dir=str(destination), prompt_config=config, **targets)
    return ExtractionResult(document_id=document_id, state=state, output_dir=destination)
