"""Offline schema, rendering and source-quote checks. Does not call an LLM."""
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


def normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def main():
    settings = runpy.run_path(str(HERE / "example_config.py"))
    config = settings["PROMPT_CONFIG"]
    skeletons = settings["SKELETON_EXAMPLES"]
    materials = settings["MATERIAL_EXAMPLES"]
    samples = settings["SAMPLE_EXAMPLES"]
    create_skeleton_table(config).validate_python(skeletons)
    material_model = create_material_dimension_item_model(
        settings["MATERIAL_USER_GOAL"],
        material_direct_goal=settings["MATERIAL_DIRECT_GOAL"], prompt_config=config,
    )
    sample_model = create_sample_fact_item_model(
        settings["SAMPLE_USER_GOAL"], sample_direct_goal=settings["SAMPLE_DIRECT_GOAL"],
    )
    for model, rows in ((material_model, materials), (sample_model, samples)):
        for row in rows:
            if "input" in row and "output" in row:
                example = row
                row = example["output"]
                assert example["provenance"].startswith("Synthetic teaching example")
                assert example["input"]["source_text"]
                for field in ("material_name", "material_type", "material_state"):
                    if example["input"][field]:
                        assert row[field] == example["input"][field]
                    else:
                        assert field not in row
            unknown = set(row) - set(model.model_fields)
            assert not unknown, f"Unexpected output fields: {unknown}"
            model.model_validate(row)
    validate_prompt_assets(
        config,
        sample_user_goal=settings["SAMPLE_USER_GOAL"],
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
    for item in index["examples"]:
        paragraphs = sources[item["paper"]]
        for paragraph_id in item["source_paragraph_ids"]:
            assert paragraph_id in paragraphs, f"Missing source paragraph: {paragraph_id}"
        if item["file"] == "skeleton_examples.json":
            evidence = " ".join(paragraphs[key] for key in item["source_paragraph_ids"])
            for quote in skeletons[item["index"]]["source_quote"]:
                assert normalize(quote) in evidence, f"Quote not found ({item['paper']}): {quote}"
            for material_index in item["selected_material_example_indices"]:
                material = materials[material_index]
                refs = skeletons[item["index"]]["materials"]
                assert any(
                    ref["name"] == material["material_name"]
                    and ref["role"] == material["material_type"]
                    and ref["state"] == material["material_state"]
                    for ref in refs
                ), f"Material example {material_index} does not match its skeleton reference"
    assert len(skeletons) == 5 and len(samples) == 3
    allowed = {r.key for r in config.material_roles}
    assert allowed == {"cathode_material", "anode_material", "electrolyte", "separator_or_interlayer"}
    for row in skeletons:
        assert all(m["role"] in allowed for m in row["materials"])
    print(f"PASS: {len(skeletons)} skeleton, {len(materials)} material and {len(samples)} sample examples")
    print("PASS: configured schemas, both prompt languages, material identities and source-quote checks")
    print("No API calls. Source-quote checks require the original XML files at source_index.json paths.")


if __name__ == "__main__":
    main()
