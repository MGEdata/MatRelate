# Prompt layout and scenario selection

The public import entry is always `prompts`. Markdown and language-specific Python
entry points live together at `prompts/en` and `prompts/zh`; there is no
`templates` directory or user-configurable prompt path.

```text
prompts/
  __init__.py
  rendering.py
  en/
    skeleton.py / skeleton.md
    material.py / material.md
    sample.py / sample.md
    check.py / check.md
    correction.py / correction.md
    skeleton_definition.md
  zh/
    (the same file layout)
  cathode AND fabricat AND batter/
    skeleton_examples.json
    material_examples.json
    sample_examples.json
  welding_examples_en/
  welding_examples_zh/
```

Edit the active English scenario, material roles and extraction goals directly in
`example_usage.py`. Select a few-shot directory with:

```python
EXAMPLE_FOLDER = "cathode AND fabricat AND batter"
PROMPT_CONFIG = PromptConfig(
    scene=MATERIAL_PROCESS_SCENE,
    material_roles=MATERIAL_ROLES,
    domain_definitions=DOMAIN_DEFINITIONS,
    examples_dir=EXAMPLE_FOLDER,
)
```

The folder must be inside `prompts` and contain all three JSON example files.
An individual `*_examples=[]` disables that stage's examples; an inline list overrides
its file. With no directory and no inline examples, no examples are injected.
Choosing an example folder does not execute Python files or change material roles
or goals. Keep the example role keys and goal fields aligned with the main settings.

The historical welding examples were moved, not deleted. They are not selected
automatically. The cathode directory's `example_config.py` is an English reference
snapshot for validating the supplied examples, not the active main configuration.

## Materials bound to processing steps

Both sample and material prompts use `processing_params: List[Dict[str, Any]]`.
Each ordered entry has a step name and a parameter dictionary containing a
`materials` list of objects with `name` and optional `role`, `state` and `size`. The list position expresses
process order, while nesting identifies which materials belong to each step.
Use step names and material identities to distinguish independent preparation
branches; their relative timing must not be invented.

The same material may recur at different steps with different reported states.
Do not copy the final state or the whole specimen material list into every step.
A local role is included only when a configured role is supported; omit role for
precursors, solvents or whole intermediates without an applicable role.
Omit unreported states and omit materials entirely when no participant can be
identified. These local inputs do not automatically become
top-level material entities. Existing top-level materials remain the overview.

Material dimensions belong in the corresponding `materials[].size`, retaining
dimension type, units, ranges and qualifiers. Use `state` to distinguish reported
before/after stages, with separate occurrences when both sizes are reported.
Omit unreported size. Tool/mold geometry, amounts and other parameters remain
inside the corresponding step. No separate input/output dimension dictionaries
or additional spreadsheet columns are introduced.
No step IDs, material IDs or dependency fields are introduced. The battery,
perovskite and EMI few-shot sample/material files demonstrate this structure.
Their previous recipe values, dimensions and performance targets are retained.

Material/sample records and final results recursively omit missing fields on
serialization, including null/blank values and containers left empty after
cleanup. Known material names survive without unknown role/state/size/amount keys;
valid zero and false values survive too. Internal validation defaults and the
complete prompt field catalogs remain available; a catalog is not a filled
extraction record. Table exports retain their configured columns, so missing
values can still appear as blank spreadsheet cells.

## Final table headers

`csv_exporter.py` and `material_export.py` produce one final row per specimen.
Each configured material role receives at least one complete set of columns:

```text
precursor_1__material_name
precursor_1__material_state
precursor_1__processing_method
precursor_1__processing_params
precursor_1__material_classes
precursor_1__structure_description
precursor_1__constituents
precursor_1__composition_ratios
precursor_1__BET_surface_area_value
...
```

Multiple entities in the same role add numbered groups (`precursor_2__...`, etc.),
using the maximum count found in that export. Absent roles retain blank columns.
All configured material targets are included, even if values are absent. Additional
entity fields are retained too. Repeated references to the same entity share one
column group instead of duplicating the entity or specimen row.

Compositions and process structures remain JSON cells. Original `materials` and
`material_entities` are also preserved, and the separate material sheet is retained.
Unexpected role keys and conflicting values for the same entity raise an error
instead of silently discarding data.

Material composition now uses constituent objects with source amounts and their
reference bases, plus ordered group ratios. See `docs/material_entity_schema.md`.
The battery material examples include explicitly synthetic input/output teaching
pairs as well as paper-derived output examples; only the output object is the
extraction contract. Example input text and wrapper keys are not result fields.

New `05_deep_result/result.json` files also store role/goal settings, so later batch
exports reproduce the configured headers. Old JSON files without those settings
can only infer roles present in their data unless explicit settings are supplied
to the export functions.
