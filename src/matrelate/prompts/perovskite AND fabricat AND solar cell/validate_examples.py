"""Offline schema, rendering, provenance and metric checks. No LLM/API calls."""
import json
import re
import runpy
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from matrelate.layered_models import (
    create_skeleton_table, create_material_dimension_item_model,
    create_sample_fact_item_model,
)
from matrelate.prompts.rendering import validate_prompt_assets


def normalize(value):
    return re.sub(r"\s+", " ", value).strip()


def main():
    settings = runpy.run_path(str(HERE / "example_config.py"))
    config = settings["PROMPT_CONFIG"]
    skeletons = settings["SKELETON_EXAMPLES"]
    materials = settings["MATERIAL_EXAMPLES"]
    samples = settings["SAMPLE_EXAMPLES"]
    assert {role.key for role in config.material_roles} == {
        "absorber_material", "charge_transport_material", "electrode", "interface_modifier",
    }
    for skeleton in skeletons:
        for marker in ("specimen label:", "materials:", "processing:", "device configuration:",
                       "test method:", "test conditions:", "test object:"):
            assert marker in skeleton["data_features"]
        assert "layer functions:" in skeleton["data_features"]
    assert len(skeletons) == len(materials) == len(samples) == 6
    create_skeleton_table(config).validate_python(skeletons)
    models = [
        (create_material_dimension_item_model(
            settings["MATERIAL_USER_GOAL"],
            material_direct_goal=settings["MATERIAL_DIRECT_GOAL"], prompt_config=config,
        ), materials),
        (create_sample_fact_item_model(
            settings["SAMPLE_USER_GOAL"], sample_direct_goal=settings["SAMPLE_DIRECT_GOAL"],
        ), samples),
    ]
    for model, rows in models:
        for row in rows:
            unknown = set(row) - set(model.model_fields)
            assert not unknown, f"Unexpected output fields: {unknown}"
            model.model_validate(row)
            assert "specimen_id" not in row and "entity_id" not in row
    validate_prompt_assets(
        config, sample_user_goal=settings["SAMPLE_USER_GOAL"],
        sample_direct_goal=settings["SAMPLE_DIRECT_GOAL"],
        material_user_goal=settings["MATERIAL_USER_GOAL"],
        material_direct_goal=settings["MATERIAL_DIRECT_GOAL"],
    )
    index = json.loads((HERE / "source_index.json").read_text(encoding="utf-8"))
    sources = {}
    for paper in index["papers"]:
        root = ET.parse(paper["path"]).getroot()
        sources[paper["id"]] = {
            node.attrib["id"]: normalize("".join(node.itertext()))
            for node in root.iter() if "id" in node.attrib
        }
    seen = set()
    for item in index["examples"]:
        key = (item["file"], item["index"])
        assert key not in seen, f"Duplicate provenance entry: {key}"
        seen.add(key)
        paragraphs = sources[item["paper"]]
        assert all(pid in paragraphs for pid in item["source_paragraph_ids"])
        evidence = " ".join(paragraphs[pid] for pid in item["source_paragraph_ids"])
        if item["file"] == "skeleton_examples.json":
            skeleton = skeletons[item["index"]]
            assert item["paired_sample_index"] == item["index"]
            for quote in skeleton["source_quote"]:
                assert normalize(quote) in evidence, f"Quote not found ({item['paper']}): {quote}"
            for material_index in item["selected_material_example_indices"]:
                material = materials[material_index]
                assert any(
                    ref["name"] == material["material_name"]
                    and ref["role"] == material["material_type"]
                    and ref["state"] == material["material_state"]
                    for ref in skeleton["materials"]
                ), f"Material {material_index} does not match its skeleton reference"
        if item["file"] == "sample_examples.json":
            evidence = paragraphs[item["performance_paragraph_id"]]
            for goal in settings["SAMPLE_USER_GOAL"]:
                value = samples[item["index"]][goal["key"] + "_value"]
                assert re.search(r"(?<![\d.])" + re.escape(value) + r"(?!\d|\.\d)", evidence), (
                    f"Metric value not found in source: {item['paper']} / {goal['key']} / {value}"
                )
    assert seen == {(name, i) for name in (
        "skeleton_examples.json", "material_examples.json", "sample_examples.json"
    ) for i in range(6)}
    expected = [
        ("24.56", "1.16", "25.57", "82.8", "%"),
        ("10.01", "1.52", "7.75", "0.85", "1"),
        ("26.20", "1.205", "25.51", "85.27", "%"),
        ("14.12", "1.081", "18.33", "0.712", "1"),
        ("19.8", "1.11", "22.94", "77.57", "%"),
        ("7.78", "1.431", "7.32", "74.69", "%"),
    ]
    for sample, values in zip(samples, expected):
        actual = tuple(sample[goal["key"] + "_value"] for goal in settings["SAMPLE_USER_GOAL"])
        assert actual + (sample["fill_factor_unit"],) == values
    print("PASS: 6 skeleton, 6 material and 6 sample examples; 18 provenance mappings")
    print("PASS: configured schemas, both prompt languages, material identities, exact normalized source quotes and photovoltaic values")
    print("No API calls. These checks do not replace scientific review or verify unavailable supplementary figures.")


if __name__ == "__main__":
    main()
