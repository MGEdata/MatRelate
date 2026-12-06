"""File-backed prompt builders. Only {{identifier}} tokens are substituted, once."""
import json
import os
import re
from pathlib import Path

from matrelate.prompt_config import resolve_prompt_config
from matrelate.layered_models import (
    build_material_dimension_output_pattern, build_sample_user_goal_output_pattern,
    format_direct_goal_list, format_material_user_goal_list, format_sample_user_goal_list,
    create_skeleton_table, build_skeleton_output_pattern, SkeletonCheckItem,
)

PROMPT_ROOT = Path(__file__).resolve().parent
TOKEN = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")


def as_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


def render_template(stage, lang, context, config):
    if lang not in {"zh", "en"}:
        raise ValueError(f"Unsupported prompt language: {lang}")
    path = PROMPT_ROOT / lang / f"{stage}.md"
    template = path.read_text(encoding="utf-8-sig")
    missing = sorted(set(TOKEN.findall(template)) - context.keys())
    if missing:
        raise ValueError(f"{path}: unknown placeholders: {', '.join(missing)}")
    # Replacement values are never evaluated or scanned again (source may contain braces).
    return TOKEN.sub(lambda match: str(context[match.group(1)]), template)


def examples(stage, override, config):
    if override is not None:
        return as_json(override)
    if not config.examples_dir:
        return "[]"
    return as_json(load_examples(stage, config.examples_dir))


def load_examples(stage, examples_dir):
    if stage not in {'skeleton', 'material', 'sample'}:
        raise ValueError('Unsupported example stage.')
    folder = Path(examples_dir).expanduser()
    folder = (folder if folder.is_absolute() else PROMPT_ROOT / folder).resolve()
    if not folder.is_relative_to(PROMPT_ROOT.resolve()):
        raise ValueError("examples_dir must be a folder inside prompts")
    return json.loads((folder / f"{stage}_examples.json").read_text(encoding="utf-8-sig"))


def _domain_definitions(config, definition):
    """User-authored scenario definitions.

    ``DSH_DROP_RANGE_GUARD=1`` removes only the clauses that forbid subdividing a
    reported rate *range*, keeping the explicit "split every discrete C-rate"
    instruction. Used to test whether those guard clauses suppress enumeration.
    """
    text = definition(config.domain_definitions)
    if os.getenv("DSH_DROP_RANGE_GUARD") and text:
        sentences = re.split(r"(?<=\.)\s+", text)
        kept = [s for s in sentences if "range" not in s.lower()]
        text = " ".join(kept).strip()
    return text


def common_context(raw_text, lang, prompt_config, sample_user_goal=None, sample_direct_goal=None,
                   material_user_goal=None, material_direct_goal=None):
    """Shared inputs and all node output patterns; builders only add node input data."""
    config = resolve_prompt_config(prompt_config)
    metrics = ", ".join(filter(None, [format_sample_user_goal_list(sample_user_goal), format_direct_goal_list(sample_direct_goal)]))
    substitutions = {"scene": config.scene, "target_metrics": metrics}
    def definition(text):
        # Support the two documented tokens inside user-authored definitions only.
        return re.sub(r"\{(scene|target_metrics)\}", lambda m: substitutions[m.group(1)], text)
    source = raw_text if raw_text else ("源文档以页面图片形式提供，请依据附图。" if lang == "zh" else "The source document is attached as page images. Use the images.")
    # Fixed definitions live next to each language's Markdown and Python entry points.
    definition_file = PROMPT_ROOT / lang / "skeleton_definition.md"
    skeleton_pattern = as_json(build_skeleton_output_pattern())
    context = {
        "scene": config.scene,
        "skeleton_definition": definition_file.read_text(encoding="utf-8-sig"),
        "domain_definitions": _domain_definitions(config, definition),
        "material_roles": as_json([r.model_dump() for r in config.material_roles]),
        "source_block": source, "target_metrics": metrics,
        "extract_skeleton_pattern": skeleton_pattern,
        "check_skeleton_pattern": as_json(
            SkeletonCheckItem(check_passed=True, problem_description=[]).model_dump(mode="json")
        ),
        # The corrector is a sub-stage of check_skeleton and returns a full skeleton.
        "correct_skeleton_pattern": skeleton_pattern,
        "extract_global_dim_pattern": as_json(
            build_material_dimension_output_pattern(material_user_goal, material_direct_goal)
        ),
        "extract_fact_table_pattern": as_json(
            build_sample_user_goal_output_pattern(sample_user_goal, sample_direct_goal)
        ),
        "material_user_goal_text": format_material_user_goal_list(material_user_goal),
        "material_direct_goal_text": format_direct_goal_list(material_direct_goal) or "None",
        "skeleton_schema": as_json(create_skeleton_table(config).json_schema()),
    }
    return config, context


def skeleton_prompt(raw_text=None, sample_user_goal=None, sample_direct_goal=None, prompt_config=None, lang="en"):
    config, context = common_context(raw_text, lang, prompt_config, sample_user_goal, sample_direct_goal)
    context["examples"] = examples("skeleton", config.skeleton_examples, config)
    return render_template("skeleton", lang, context, config)


def check_prompt(skeleton_json, source_text=None, COT="", diff_factors_example="", sample_user_goal=None, sample_direct_goal=None, prompt_config=None, lang="en"):
    config, context = common_context(source_text, lang, prompt_config, sample_user_goal, sample_direct_goal)
    context.update(skeleton_json=skeleton_json, cot_block=f"<previous_analysis>\n{COT}\n</previous_analysis>" if COT and COT.strip() else "", diff_factors_example=diff_factors_example)
    return render_template("check", lang, context, config)


def correction_prompt(skeleton_json, COT="", source_text=None, inspection_data=None, diff_factors_example="", lang="en", prompt_config=None, sample_user_goal=None, sample_direct_goal=None):
    config, context = common_context(source_text, lang, prompt_config, sample_user_goal, sample_direct_goal)
    context.update(skeleton_json=skeleton_json, inspection_json=as_json(inspection_data or {}),
        cot_block=f"<previous_analysis>\n{COT}\n</previous_analysis>" if COT and COT.strip() else "", diff_factors_example=diff_factors_example)
    return render_template("correction", lang, context, config)


def material_prompt(material_name, material_type, distinguishing_factor, raw_text=None, material_user_goal=None, material_direct_goal=None, prompt_config=None, lang="en"):
    config, context = common_context(
        raw_text, lang, prompt_config,
        material_user_goal=material_user_goal, material_direct_goal=material_direct_goal,
    )
    roles = {r.key: r for r in config.material_roles}
    if material_type not in roles:
        raise ValueError(f"Unconfigured material role: {material_type}")
    context.update(material_name=material_name, material_type=material_type, material_role=as_json(roles[material_type].model_dump()),
        distinguishing_factor=distinguishing_factor,
        examples=examples("material", config.material_examples, config))
    return render_template("material", lang, context, config)


def sample_prompt(skeleton_item, raw_text=None, sample_user_goal=None, sample_direct_goal=None, prompt_config=None, lang="en"):
    config, context = common_context(raw_text, lang, prompt_config, sample_user_goal, sample_direct_goal)
    if hasattr(skeleton_item, "model_dump"):
        skeleton_item = skeleton_item.model_dump(mode="json")
    # Validate the same contract used by extraction before rendering a downstream prompt.
    skeleton_item = create_skeleton_table(config).validate_python([skeleton_item])[0].model_dump(mode="json")
    context.update(factors=skeleton_item["data_features"], skeleton_json=as_json(skeleton_item),
        examples=examples("sample", config.sample_examples, config))
    return render_template("sample", lang, context, config)


def validate_prompt_assets(prompt_config=None, sample_user_goal=None, sample_direct_goal=None,
                           material_user_goal=None, material_direct_goal=None):
    """Fail before paid calls on missing files, invalid examples or misspelled tokens."""
    config = resolve_prompt_config(prompt_config)
    for lang in ("zh", "en"):
        skeleton_prompt("preflight", sample_user_goal, sample_direct_goal, config, lang)
        check_prompt("[]", "preflight", sample_user_goal=sample_user_goal,
                     sample_direct_goal=sample_direct_goal, prompt_config=config, lang=lang)
        correction_prompt("[]", source_text="preflight", prompt_config=config, lang=lang,
                          sample_user_goal=sample_user_goal, sample_direct_goal=sample_direct_goal)
        material_prompt("preflight", config.material_roles[0].key, "preflight", "preflight",
                        material_user_goal, material_direct_goal, config, lang)
        sample_prompt(build_skeleton_output_pattern()[0] | {"materials": [], "data_features": "preflight"},
                      "preflight", sample_user_goal, sample_direct_goal, config, lang=lang)
