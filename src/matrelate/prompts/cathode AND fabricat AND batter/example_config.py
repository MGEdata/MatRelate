"""English reference configuration; active editable settings are in example_usage.py."""
import json
from pathlib import Path
from matrelate.prompt_config import PromptConfig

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
DOMAIN_DEFINITIONS = ""
PROMPT_CONFIG = PromptConfig(
    scene=MATERIAL_PROCESS_SCENE,
    material_roles=MATERIAL_ROLES,
    domain_definitions=DOMAIN_DEFINITIONS,
    examples_dir=EXAMPLE_FOLDER,
)
MATERIAL_USER_GOAL = [
    {"key": "BET_surface_area", "label": "BET specific surface area",
     "description": "Surface area per unit mass determined from a gas adsorption isotherm using the Brunauer-Emmett-Teller (BET) method, typically expressed in m2/g."},
]
MATERIAL_DIRECT_GOAL = []
SAMPLE_USER_GOAL = [
    {"key": "specific_capacity", "label": "discharge specific capacity",
     "description": "Charge transferred during discharge per unit reference mass, typically expressed in mAh/g."},
    {"key": "charge_specific_capacity", "label": "charge specific capacity",
     "description": "Charge transferred during charging per unit reference mass, typically expressed in mAh/g."},
    {"key": "discharge_voltage_plateau", "label": "discharge voltage plateau",
     "description": "Approximately constant cell voltage over a plateau region of a discharge curve, expressed in V."},
    {"key": "voltage_hysteresis", "label": "voltage hysteresis",
     "description": "Voltage difference between corresponding charge and discharge plateaus, expressed in V or mV."},
    {"key": "coulombic_efficiency", "label": "Coulombic efficiency",
     "description": "Ratio of recovered charge to supplied charge for the corresponding electrochemical cycle, expressed as a fraction or percentage."},
    {"key": "current_density", "label": "Applied charge/discharge current density",
     "description": "Applied charge/discharge current per unit electrode area or reference mass, typically expressed in mA/cm2 or A/g."},
    {"key": "areal_capacity", "label": "Areal capacity",
     "description": "Charge capacity per unit electrode area, typically expressed in mAh/cm2; it can describe a measured capacity or a prescribed plating/stripping capacity."},
    {"key": "c_rate", "label": "Charge/discharge C-rate",
     "description": "Charge/discharge rate relative to a reference capacity; a rate of n C corresponds nominally to charging or discharging that capacity in 1/n hours."},
    {"key": "cycle_number", "label": "Cycle number / cycle count",
     "description": "Cycle index or accumulated cycle count associated with a reported electrochemical result."},
]
# Optional direct-text targets are disabled; requested quantities use name/value/unit.
SAMPLE_DIRECT_GOAL = []

EXAMPLE_DIR = Path(__file__).resolve().parent
SKELETON_EXAMPLES = json.loads((EXAMPLE_DIR / "skeleton_examples.json").read_text(encoding="utf-8"))
MATERIAL_EXAMPLES = json.loads((EXAMPLE_DIR / "material_examples.json").read_text(encoding="utf-8"))
SAMPLE_EXAMPLES = json.loads((EXAMPLE_DIR / "sample_examples.json").read_text(encoding="utf-8"))
