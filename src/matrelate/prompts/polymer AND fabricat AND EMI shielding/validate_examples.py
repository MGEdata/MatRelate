"""Offline validation of EMI examples, role identities and XML provenance."""
import json
import re
import runpy
import sys
from pathlib import Path
import xml.etree.ElementTree as ET
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from matrelate.layered_models import create_skeleton_table, create_material_dimension_item_model, create_sample_fact_item_model
from matrelate.prompts.rendering import validate_prompt_assets

def norm(value):
    return re.sub(r"\s+", " ", value).strip()

def main():
    c = runpy.run_path(str(HERE / "example_config.py"))
    sk, ma, sa = (c[k] for k in ("SKELETON_EXAMPLES", "MATERIAL_EXAMPLES", "SAMPLE_EXAMPLES"))
    assert (len(sk), len(ma), len(sa)) == (6, 6, 6)
    create_skeleton_table(c["PROMPT_CONFIG"]).validate_python(sk)
    for model, rows in [
        (create_material_dimension_item_model(c["MATERIAL_USER_GOAL"], material_direct_goal=[], prompt_config=c["PROMPT_CONFIG"]), ma),
        (create_sample_fact_item_model(c["SAMPLE_USER_GOAL"], sample_direct_goal=[]), sa),
    ]:
        for row in rows:
            assert not set(row).difference(model.model_fields), set(row).difference(model.model_fields)
            model.model_validate(row)
    validate_prompt_assets(c["PROMPT_CONFIG"], c["SAMPLE_USER_GOAL"], [], c["MATERIAL_USER_GOAL"], [])
    ix = json.loads((HERE / "source_index.json").read_text(encoding="utf-8"))
    papers = []
    for paper in ix["papers"]:
        root = ET.parse(paper["path"]).getroot()
        papers.append({node.attrib["id"]: norm("".join(node.itertext())) for node in root.iter() if "id" in node.attrib})
    for entry in ix["examples"]:
        i, p = entry["skeleton_index"], papers[entry["paper"]]
        assert i == entry["sample_index"]
        full = " ".join(p.values())
        assert all(norm(q) in full for q in sk[i]["source_quote"])
        evidence = " ".join(p[k] for k in entry["performance_paragraph_ids"])
        for goal in c["SAMPLE_USER_GOAL"]:
            val = sa[i].get(goal["key"] + "_value")
            if val:
                assert re.search(r"(?<![\d.])" + re.escape(val) + r"(?![\d.])", evidence), (i, goal["key"], val)
        for j in entry["selected_material_example_indices"]:
            assert any(r["name"] == ma[j]["material_name"] and r["role"] == ma[j]["material_type"] and r["state"] == ma[j]["material_state"] for r in sk[i]["materials"])
    for i, entry in enumerate(ix["material_examples"]):
        evidence = " ".join(papers[entry["paper"]][k] for k in entry["paragraph_ids"])
        for goal in c["MATERIAL_USER_GOAL"]:
            val = ma[i].get(goal["key"] + "_value")
            if val:
                assert val in evidence, (i, goal["key"])
    assert "0% strain" in sk[1]["data_features"] and "200% strain" in sk[2]["data_features"]
    assert "electrical_conductivity_value" not in sa[4]
    assert "emi_total_shielding_effectiveness_value" not in sa[5]
    print("PASS: 6 skeleton / 6 material / 6 sample examples, five XML sources, roles, identities, schemas and prompt rendering")
    print("PASS: source quotes and numeric performance evidence; strain separation and cross-method isolation")
    print("No API calls; not a substitute for full scientific review.")

if __name__ == "__main__":
    main()
