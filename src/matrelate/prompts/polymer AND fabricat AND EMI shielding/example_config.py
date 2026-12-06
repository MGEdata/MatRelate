"""EMI composite scene; loaded by example_usage_emi.py."""
import json
from pathlib import Path
from matrelate.prompt_config import PromptConfig

EXAMPLE_FOLDER = "polymer AND fabricat AND EMI shielding"
MATERIAL_PROCESS_SCENE = "fabrication of polymer-based electromagnetic interference shielding composites"
MATERIAL_ROLES = [
    {
        "key": "polymer_matrix",
        "label": "Polymer matrix / fibrous scaffold",
        "description": "The continuous polymer phase, elastomer, thermoset system including its curing formulation, or polymeric fiber network providing structural support. Store curing agents and crosslinkers as constituents/process inputs of the resin system, not as a second independent matrix. Keep the matrix entity to the resin system itself: never fold a separately reported additive (surfactant, porogen, flame retardant, foaming agent) into the matrix name. Conducting polymers serving as conductive networks are not automatically matrices."
    },
    {
        "key": "conductive_loss_filler",
        "label": "Conductive / electric-loss phase",
        "description": "Source-supported components forming conductive networks, including carbon nanomaterials, MXenes, metals, liquid metals and conducting polymers. Preserve preformed hybrids as single entities; do not duplicate their internal components as independently added fillers. A monomer, salt or precursor that becomes conductive only after reacting during the current process is not a filler: record the converted product instead (PEDOT not EDOT, Ag not AgNO3, polypyrrole not pyrrole)."
    },
    {
        "key": "magnetic_or_dielectric_filler",
        "label": "Magnetic / dielectric functional phase",
        "description": "Source-supported magnetic or dielectric/polarization-enhancing functional components. Do not infer a magnetic or dielectric role for every MOF/ZIF, nor from a material's name or elemental composition alone (Fe-, Co-, Ni- or P-containing salts are not automatically magnetic or dielectric fillers); require a statement that the component provides magnetic, dielectric or polarization loss, or that it acts as a dielectric/impedance-matching phase in this composite (clay minerals, BaTiO3, BN, TiO2 and similar dielectric fillers qualify on that basis). A multifunctional hybrid receives one source-supported primary role without denying its other functions."
    },
    {
        "key": "interfacial_or_structural_modifier",
        "label": "Interfacial coupling / pore-forming modifier",
        "description": "Functional additives that do not form the conductive, magnetic or dielectric network but control dispersion, interfaces, pore formation, doping, crosslinking or fire retardancy during the current composite fabrication (for example surfactants, coupling agents, foaming agents, dopants, crosslinkers, flame retardants such as ammonium polyphosphate), whether retained or consumed. Curing agents and crosslinkers that constitute the resin system may stay inside the resin formulation. Exclude only ordinary solvents, wash reagents and consumable synthesis reagents (oxidants, initiators, catalysts, monomers, precursors); those belong to processing_params and must not appear as materials."
    }
]
DOMAIN_DEFINITIONS = (
    "EMI strict input-material state (this scene only):\n"
    "- For skeleton materials and material entities, state means the source-reported input-material "
    "state before the current specimen-fabrication process. This scene-specific definition overrides "
    "the general allowance for processed or in-device material states. Include only existing "
    "composition, formulation, physical form or pretreatment that the source explicitly associates "
    "with the material as supplied to that process. Leave state empty if unreported; do not infer it.\n"
    "- Do not put changes introduced during the current fabrication process, the completed specimen's "
    "composition or structure, or downstream test conditions/results into an input material's state. "
    "A material modified before being introduced into the current process may retain that documented "
    "input state; modification produced by the current process is not an input state.\n"
    "- Material-property extraction is limited to the identified input material or its explicitly "
    "identified constituents in that input state. Do not expand the target to its processed coating, "
    "modified scaffold or completed composite by treating these as later states of the input. "
    "A completed shielding film, fiber, mat, fabric or composite is a specimen; whole-specimen "
    "results belong only to specimen-performance extraction, even when that specimen is later "
    "used as a scaffold or filler in another specimen, in which case it may be listed as an input "
    "entity but must not carry a filler role or any of its own shielding/conductivity results. "
    "Keep supported identity and preparation information when no eligible input-material property "
    "is reported.\n"
    "- Material admission (applies to skeleton materials and material_entities): list a substance "
    "as a material only if it is a structural or functional constituent of the composite being "
    "fabricated. Do NOT list: (a) solvents, water, wash or pH-adjusting reagents, atmosphere or "
    "drying gases - these belong only to processing_params; (b) oxidants, initiators, catalysts, "
    "monomers or precursors consumed while building the composite - record them in the "
    "processing_params of the step where they act, and for (c) monomers or precursors that are "
    "converted during the current process list the converted product instead. Crosslinkers, curing "
    "agents, dopants and flame retardants are legitimate constituents: keep them as materials "
    "(inside the resin formulation or as modifiers), do not discard them. A substance that "
    "fits none of the four roles must be omitted rather than assigned the closest role; assign a "
    "role only when the source states or directly implies that function.\n"
    "- Apply this definition during skeleton generation, checking/correction and material-property "
    "extraction. It does not remove fabrication steps or specimen-performance results. Local "
    "materials entries inside processing_params still describe the material at that specific step, "
    "with output states explicitly marked as outputs. The strict input-state definition does not "
    "apply to the battery or perovskite device scenes."
)
MATERIAL_USER_GOAL = [
    {
        "key": "youngs_modulus",
        "label": "Young's modulus",
        "description": "Ratio of uniaxial stress to strain in the linear elastic regime of a material, typically expressed in MPa or GPa."
    },
    {
        "key": "glass_transition_temperature",
        "label": "Glass transition temperature",
        "description": "Temperature characterizing the transition of an amorphous polymer phase between glassy and rubbery behavior, commonly denoted Tg."
    },
    {
        "key": "electrical_conductivity",
        "label": "Filler electrical conductivity",
        "description": "Electrical conductivity of the conductive filler itself, characterizing charge transport within the filler material, typically expressed in S/cm or S/m."
    },
    {
        "key": "saturation_magnetization",
        "label": "Saturation magnetization",
        "description": "Magnetization at magnetic saturation, commonly expressed per unit mass or volume, such as emu/g or A/m."
    },
    {
        "key": "relative_permittivity",
        "label": "Relative permittivity",
        "description": "Dimensionless ratio of a material's permittivity to vacuum permittivity; it may have real and imaginary components and depends on frequency."
    },
    {
        "key": "specific_surface_area",
        "label": "Specific surface area",
        "description": "Surface area per unit mass of a material, commonly characterized by gas adsorption methods such as BET and expressed in m2/g."
    },
    {
        "key": "surface_tension",
        "label": "Surface tension",
        "description": "Interfacial free energy per unit area, or force per unit length, at a liquid surface, commonly expressed in mN/m."
    }
]
MATERIAL_DIRECT_GOAL = []
SAMPLE_USER_GOAL = [
    {
        "key": "emi_total_shielding_effectiveness",
        "label": "Total EMI shielding effectiveness (SET)",
        "description": "Total electromagnetic shielding effectiveness, SET = -10 log10(T), where T is the transmitted-to-incident power ratio; expressed in dB."
    },
    {
        "key": "emi_absorption_shielding_effectiveness",
        "label": "Absorption shielding effectiveness (SEA)",
        "description": "Absorption contribution to electromagnetic shielding effectiveness, SEA = -10 log10[T/(1-R)], where T and R are power transmission and reflection coefficients; expressed in dB."
    },
    {
        "key": "emi_reflection_shielding_effectiveness",
        "label": "Reflection shielding effectiveness (SER)",
        "description": "Reflection contribution to electromagnetic shielding effectiveness, SER = -10 log10(1-R), where R is the power reflection coefficient; expressed in dB."
    },
    {
        "key": "emi_se_per_thickness",
        "label": "Thickness-normalized EMI shielding effectiveness (SET/t)",
        "description": "Total electromagnetic shielding effectiveness divided by material thickness, SET/t, commonly expressed in dB/mm or dB/cm."
    },
    {
        "key": "specific_shielding_effectiveness",
        "label": "Density-normalized shielding effectiveness (SSE)",
        "description": "Total electromagnetic shielding effectiveness divided by bulk density, SET/rho (SSE), commonly expressed in dB cm3/g."
    },
    {
        "key": "thickness_normalized_specific_shielding_effectiveness",
        "label": "Density-and-thickness-normalized shielding effectiveness (SSE/t)",
        "description": "Total electromagnetic shielding effectiveness divided by bulk density and thickness, SET/(rho*t) (SSE/t), commonly expressed in dB cm2/g."
    },
    {
        "key": "near_field_shielding_effectiveness",
        "label": "Near-field shielding effectiveness",
        "description": "Attenuation of electromagnetic coupling or fields by a shield in a near-field measurement geometry, commonly expressed in dB."
    },
    {
        "key": "electrical_conductivity",
        "label": "Composite electrical conductivity",
        "description": "Electrical conductivity of the finished shielding composite, relating current density to applied electric field, typically expressed in S/cm or S/m."
    }
]
SAMPLE_DIRECT_GOAL = []
PROMPT_CONFIG = PromptConfig(scene=MATERIAL_PROCESS_SCENE, material_roles=MATERIAL_ROLES,
                             domain_definitions=DOMAIN_DEFINITIONS, examples_dir=EXAMPLE_FOLDER)
EXAMPLE_DIR = Path(__file__).resolve().parent
SKELETON_EXAMPLES = json.loads((EXAMPLE_DIR / "skeleton_examples.json").read_text(encoding="utf-8"))
MATERIAL_EXAMPLES = json.loads((EXAMPLE_DIR / "material_examples.json").read_text(encoding="utf-8"))
SAMPLE_EXAMPLES = json.loads((EXAMPLE_DIR / "sample_examples.json").read_text(encoding="utf-8"))
