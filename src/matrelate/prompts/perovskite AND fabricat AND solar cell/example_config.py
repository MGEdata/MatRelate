"""Optional perovskite reference settings; not automatically applied to example_usage.py."""
import json
from pathlib import Path

from matrelate.prompt_config import PromptConfig

EXAMPLE_FOLDER = "perovskite AND fabricat AND solar cell"
MATERIAL_PROCESS_SCENE = "fabrication of assembled perovskite solar-cell devices"
MATERIAL_ROLES = [
    {"key": "absorber_material", "label": "Perovskite absorber system",
     "description": "The source-supported perovskite absorber system used in the device, including incorporated crystallization additives. Keep precursor salts, solvents and feed ratios in composition or processing fields, not as separate device roles. Do not infer final stoichiometry from feed ratios."},
    {"key": "charge_transport_material", "label": "Charge-transport material",
     "description": "Electron- or hole-transport materials used in the device. Preserve ETL/HTL function and layer order in data_features and device configuration. Do not merge different transport materials or assume a passivator is a transport layer."},
    {"key": "electrode", "label": "Electrode / conductive contact",
     "description": "Source-supported transparent conductive contacts and metal or carbon electrodes. Distinguish front/back contacts by processing context and device stack; retain separate occurrences if the same material serves both contacts. Sputtering targets and process reagents belong to the associated preparation steps."},
    {"key": "interface_modifier", "label": "Interface modifier / functional interlayer",
     "description": "Explicit surface passivation agents or functional interlayers at a device interface. An additive incorporated into the absorber belongs to the absorber system; do not infer a separate interlayer or charge-transport function without source evidence."},
]
DOMAIN_DEFINITIONS = ""
# (
#     "Use component-level material roles, not a flat inventory of precursor salts and solvents. "
#     "A component may be formed in situ: retain its on-substrate deposition and conversion in device "
#     "processing_params; do not invent a separately prepared input or duplicate its full process chain "
#     "in the material entity. Independent upstream material synthesis belongs to the material entity. "
#     "data_features uses specimen label, material names, processing route, device configuration, test "
#     "method, test conditions and test object. Use source labels; if absent say not reported, without "
#     "inventing a source identifier. Do not add metric whitelists or performance values. Separate "
#     "explicitly reported scan directions, illumination levels, aging conditions and measurement stages; "
#     "do not fabricate subdivisions of a range or call different conditions parallel replicates. "
#     "Center each skeleton on the actual tested device and link its source-supported fabrication steps. "
#     "Sequential layer deposition, treatment, annealing and electrode integration form one process chain, "
#     "not independent specimens unless independently tested. Distinguish additive formulations, precursor "
#     "states, device stacks, control/modified branches, rigid/flexible devices, cells/modules, measurement "
#     "methods, scan directions and test conditions. Do not transfer materials or recipes across papers, "
#     "device branches or characterization-only structures. A reported layer stack establishes composition "
#     "and order, not an unreported deposition recipe. Store the upstream preparation of an input's stated "
#     "initial state in the material entity and downstream device fabrication in the sample. Keep dosage, "
#     "film thickness and device-layer function separate from starting-material state. Do not infer salt "
#     "recipes from final absorber formulae or final stoichiometry from feed ratios. Separate champion, mean, "
#     "forward/reverse J-V, stabilized MPP, EQE-integrated current and aging results. Preserve FF as a fraction "
#     "or percent exactly as reported. Do not combine metrics from different devices or test methods. "
#     "Skeletons identify the object and conditions; numerical target values belong to sample extraction. "
#     "Parallel devices at the same condition are not separate skeletons. Missing supporting information "
#     "does not authorize filling unknown recipes, device areas, illumination settings or scan directions."
# )
PROMPT_CONFIG = PromptConfig(
    scene=MATERIAL_PROCESS_SCENE,
    material_roles=MATERIAL_ROLES,
    domain_definitions=DOMAIN_DEFINITIONS,
    examples_dir=EXAMPLE_FOLDER,
)
# Role coverage (not mandatory values): absorber -> band_gap;
# charge transport -> carrier_mobility/electrical_conductivity;
# electrode -> sheet_resistance/optical_transmittance/work_function;
# interface modifier or interlayer -> relative_permittivity.
# Applicability is source-dependent; never fill a role merely to satisfy coverage.
MATERIAL_USER_GOAL = [
    {"key": "band_gap", "label": "Band gap",
     "description": "Energy gap between valence and conduction electronic states; optical and electronic band gaps describe their respective excitation or energy-level contexts, typically in eV."},
    {"key": "carrier_mobility", "label": "Carrier mobility",
     "description": "Ratio of electron or hole drift velocity to the applied electric field, typically expressed in cm2/(V s)."},
    {"key": "electrical_conductivity", "label": "Electrical conductivity",
     "description": "Electronic electrical conductivity of a material or film, relating current density to applied electric field, typically expressed in S/cm or S/m."},
    {"key": "work_function", "label": "Work function",
     "description": "Energy required to remove an electron from the Fermi level of a material surface to the vacuum level, typically expressed in eV."},
    {"key": "sheet_resistance", "label": "Sheet resistance",
     "description": "In-plane resistance of a thin conductive film expressed per square, typically in ohm/sq."},
    {"key": "optical_transmittance", "label": "Optical transmittance",
     "description": "Ratio of transmitted to incident optical power at a specified wavelength or over a defined spectral averaging range, expressed as a fraction or percentage."},
    {"key": "relative_permittivity", "label": "Relative permittivity (dielectric constant)",
     "description": "Dimensionless ratio of a material's permittivity to vacuum permittivity; it may have real and imaginary components and depends on frequency."},
]
MATERIAL_DIRECT_GOAL = []
SAMPLE_USER_GOAL = [
    {"key": "power_conversion_efficiency", "label": "Power conversion efficiency (PCE)",
     "description": "Ratio of a photovoltaic device's maximum electrical output power to incident optical power under the corresponding measurement conditions, usually expressed as a percentage; also denoted PCE or eta."},
    {"key": "open_circuit_voltage", "label": "Open-circuit voltage (VOC)",
     "description": "Photovoltaic device voltage at zero external current under illumination, denoted VOC and expressed in V."},
    {"key": "short_circuit_current_density", "label": "Short-circuit current density (JSC)",
     "description": "Photovoltaic current per unit active area at zero applied voltage, denoted JSC and typically expressed in mA/cm2; values may come from J-V measurements or spectral integration of EQE/IPCE."},
    {"key": "fill_factor", "label": "Fill factor (FF)",
     "description": "Ratio of maximum photovoltaic output power to the product of open-circuit voltage and short-circuit current, FF = Pmax/(VOC * ISC), expressed as a fraction or percentage."},
]
SAMPLE_DIRECT_GOAL = [
    {"key": "device_configuration", "label": "Device configuration",
     "description": "Source-reported layer sequence or stack architecture of the current photovoltaic device, including layer/material names, their spatial order and explicitly stated alternatives."},
]

EXAMPLE_DIR = Path(__file__).resolve().parent
SKELETON_EXAMPLES = json.loads((EXAMPLE_DIR / "skeleton_examples.json").read_text(encoding="utf-8"))
MATERIAL_EXAMPLES = json.loads((EXAMPLE_DIR / "material_examples.json").read_text(encoding="utf-8"))
SAMPLE_EXAMPLES = json.loads((EXAMPLE_DIR / "sample_examples.json").read_text(encoding="utf-8"))
