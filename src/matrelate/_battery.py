"""Extraction targets and prompts for the battery preset."""

from matrelate.prompt_config import PromptConfig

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

SAMPLE_DIRECT_GOAL = []
