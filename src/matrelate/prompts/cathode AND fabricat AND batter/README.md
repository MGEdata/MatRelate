# Battery four-component few-shot examples

The active role taxonomy is cathode_material, anode_material, electrolyte, separator_or_interlayer. Unknown components are omitted, not invented.

- skeleton_examples.json: five examples. The first two are user-provided LFP rate-splitting illustrations (0.1 C and 0.2 C), not verified paper quotations. The remaining three are paper-grounded examples.
- material_examples.json: four paper-derived component entities (PN@LFS, its liquid electrolyte, def-FeMn/CNF, S@ZDC–900), followed by eight explicitly synthetic input/output teaching pairs covering active powder, dried electrode coating, liquid electrolyte, polymer gel, coated separator, alloy anode, solid electrolyte and undisclosed composition.
- sample_examples.json: three corresponding test records, paired with skeleton indices 2, 3, 4 (zero-based).
- source_index.json: paper paths, evidence locations, associations and caveats.
- example_config.py: reference settings; example_usage.py remains the active configuration.

Composition uses constituents with reported amounts and reference bases, plus ordered composition_ratios. Only components belonging to the target entity and input state enter constituents. Consumed precursors and feed ratios remain in processing_params; downstream binders, conductive additives and collectors do not enter an active-powder entity. A finished electrode/coating entity can include its own reported formulation. Material preparation is recorded in material processing_params; downstream electrode fabrication and assembly are recorded in sample processing_params. Host-only BET and Zn composition values are not transferred to the composite entity.

Synthetic pairs are self-contained teaching passages, not measurements attributed to the indexed papers. Their input/output wrappers are example metadata; actual extraction returns only the material object. See ../../docs/material_entity_schema.md for field definitions and examples. With this directory selected in example_usage.py, all material examples are injected automatically.

The first paper does not identify a separator for the selected liquid-electrolyte half-cell. The second paper only states an aqueous alkaline electrolyte in the available main text. Do not infer missing recipes. Cu foil in the third example is the source-designated counter electrode, grouped in the anode-side slot for this Cu–S configuration, not a universal counter-electrode polarity rule.

These are representative examples, not exhaustive extraction or a gold-standard benchmark. Source quotations remain unchanged. Distinct test conditions are separate records, not necessarily distinct physical cells. data_features identifies the test object and conditions, not a performance whitelist.

Run `python "prompts/cathode AND fabricat AND batter/validate_examples.py"` for offline schema, rendering, identity and source checks. No API calls.
