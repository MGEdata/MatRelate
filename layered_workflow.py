"""
Layered Async Workflow - Material Processing Data Extraction
English prompts and variables
Fix unhashable type: 'dict' issues
"""

from typing import Dict, Any, List, Optional, Type
from pydantic import BaseModel, ValidationError, Field, TypeAdapter
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

# Import LLM utilities
from llm_utils import (
    build_prompt_input,
    is_multimodal_raw_input,
    parse_json_response,
    create_retry_prompt,
    call_llm,
    validate_with_model,
    validate_llm_response,
)

from layered_models import (
    ExtractionWorkflowState,
    SkeletonTable,
    SkeletonItemHash,
    SkeletonItem,
    SkeletonCheckItem,
    create_skeleton_table,
    create_skeleton_check_model,
    create_sample_fact_item_model,
    create_deep_result_item_model,
    create_material_dimension_item_model,
    get_sample_user_goal_field_names,
)

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import hashlib
from pathlib import Path

# Import prompts
from prompts import (
    get_skeleton_prompt,
    get_material_dimension_prompt,
    get_skeleton_check_prompt,
    get_skeleton_correction_prompt,
    get_sample_fact_prompt,
)





# ==================== JSON Export Helper ====================

_json_output_dir = None


def set_json_output_dir(output_dir: str):
    """Set the output directory for JSON files"""
    global _json_output_dir
    _json_output_dir = output_dir
    if output_dir:
        Path(output_dir).mkdir(parents=True, exist_ok=True)


def _save_node_result(node_name: str, data: Any):
    """Save node result to JSON file in node-specific subfolder"""
    global _json_output_dir
    if not _json_output_dir:
        return

    try:
        # Convert Pydantic models to dict
        if hasattr(data, 'model_dump'):
            data_dict = data.model_dump(mode='json')
        elif hasattr(data, 'model_dump_json'):
            data_dict = json.loads(data.model_dump_json())
        else:
            data_dict = data

        # Debug: check skeleton length before saving
        if node_name == "01_skeleton" and 'skeleton' in data_dict:
            print(f"[DEBUG] _save_node_result: skeleton list length = {len(data_dict['skeleton'])}")

        # Create node-specific subfolder
        node_dir = Path(_json_output_dir) / node_name
        node_dir.mkdir(parents=True, exist_ok=True)

        # Save to JSON file
        output_file = node_dir / "result.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data_dict, f, ensure_ascii=False, indent=2)
        print(f"  [JSON] Saved {node_name} result to {output_file}")
    except Exception as e:
        print(f"  [JSON] Failed to save {node_name} result: {str(e)}")





def _prepare_prompt_input(prompt_text: str, raw_input: Any):
    """
    Wrap prompt text into a multimodal payload when the workflow input
    is image-based, otherwise keep the original text prompt.
    """
    return build_prompt_input(prompt_text, raw_input)


def _prompt_source_text_or_none(raw_input: Any) -> Optional[str]:
    """Only text/markdown/xml inputs should be injected into prompt text."""
    if is_multimodal_raw_input(raw_input):
        return None
    return str(raw_input)


def _empty_sample_fact(sample_user_goal: Any = None, sample_direct_goal: Any = None):
    sample_model = create_sample_fact_item_model(sample_user_goal, sample_direct_goal=sample_direct_goal)
    empty_payload = {
        "processing_params": None,
        "test_method": None,
        "test_target": None,
    }
    for field_name in get_sample_user_goal_field_names(sample_user_goal, sample_direct_goal):
        empty_payload[field_name] = None
    return sample_model(**empty_payload)


def _get_sample_user_goal(state: ExtractionWorkflowState):
    return getattr(state, "sample_user_goal", None)


def _get_sample_direct_goal(state: ExtractionWorkflowState):
    return getattr(state, "sample_direct_goal", None)


def _get_material_user_goal(state: ExtractionWorkflowState):
    return getattr(state, "material_user_goal", None)


def _get_material_direct_goal(state: ExtractionWorkflowState):
    return getattr(state, "material_direct_goal", None)


def _item_to_dict(item: Any) -> Dict[str, Any]:
    if item is None:
        return {}
    if hasattr(item, "model_dump"):
        return item.model_dump(mode="json")
    if isinstance(item, dict):
        return item
    return dict(getattr(item, "__dict__", {}))


def _get_value(item: Any, field_name: str, default: Any = None) -> Any:
    if item is None:
        return default
    if isinstance(item, dict):
        return item.get(field_name, default)
    return getattr(item, field_name, default)


# ==================== Node Functions ====================

def detect_language_node(state: ExtractionWorkflowState) -> Dict[str, Any]:
    """
    Node 0: Detect language based on input type and content
    This is the first node in the workflow.
    """
    print("=" * 60)
    print("[Step 0] Detecting Language")
    print("=" * 60)

    # Determine language based on input type
    lang = 'en'  # Default to English
    if isinstance(state.raw_text, list):
        lang = 'zh'  # Image-based (PDF) input defaults to Chinese
        print(f"[DEBUG] Input is image-based (PDF), using Chinese prompts")
    elif isinstance(state.raw_text, str):
        # Check if text contains Chinese characters
        if re.search(r'[\u4e00-\u9fff]', state.raw_text):
            lang = 'zh'
            print(f"[DEBUG] Input text contains Chinese characters, using Chinese prompts")
        else:
            print(f"[DEBUG] Input text is non-Chinese, using English prompts")
    else:
        print(f"[DEBUG] Unknown input type, defaulting to English prompts")

    print(f"[DEBUG] Detected language: {lang.upper()}")
    
    return {"lang": lang}


def extract_skeleton_node(state: ExtractionWorkflowState, llm=None) -> Dict[str, Any]:
    """
    Node 1: Extract skeleton table
    Extract all specimen lists from raw text
    """
    print("=" * 60)
    print("[Step 1] Extracting Skeleton Table - Specimen List")
    print("=" * 60)

    # Get language from state (set by detect_language_node)
    lang = getattr(state, 'lang', 'en')
    print(f"[DEBUG] Using language: {lang.upper()}")

    try:
        if llm is None:
            raise ValueError("LLM is not initialized")
        else:
            # Use prompt from prompts.py with language parameter
            prompt_text = get_skeleton_prompt(
                _prompt_source_text_or_none(state.raw_text),
                lang=lang,
                sample_user_goal=_get_sample_user_goal(state),
                sample_direct_goal=_get_sample_direct_goal(state),
                prompt_config=state.prompt_config,
            )
            prompt = _prepare_prompt_input(prompt_text, state.raw_text)

            # Use validate_llm_response with retry mechanism
            print("Calling LLM with validation and retry mechanism...")
            validated_data, COT_content, validation_error = validate_llm_response(
                prompt=prompt,
                data_model=create_skeleton_table(state.prompt_config),
                llm=llm,
                n_retry=5,
                workflow_stage="extract_skeleton",
            )

            if validation_error:
                print(f"LLM validation failed: {validation_error}")
                return {
                    "skeleton": [],
                    "skeleton_cot": COT_content,
                    "error_message": f"Skeleton extraction failed: {validation_error}",
                    "next_step": "terminate"
                }

            # Debug: check validated_data type and content
            print(f"[DEBUG] validated_data type: {type(validated_data)}")
            print(f"[DEBUG] validated_data is list: {isinstance(validated_data, list)}")
            if isinstance(validated_data, list):
                print(f"[DEBUG] validated_data length: {len(validated_data)}")
                for i, item in enumerate(validated_data):
                    print(f"[DEBUG] Item {i}: {type(item)}, materials={getattr(item, 'materials', [])}")

            # validated_data is a SkeletonTable instance (List[SkeletonItem])
            # Convert to list for the new model structure
            skeleton = validated_data if isinstance(validated_data, list) else []
            skeletonhash = []
            for i, item in enumerate(skeleton):
                # Convert list to string before hashing
                factors_str = item.data_features
                specimen_id = str(abs(hash(factors_str)))
                print(f"[DEBUG] Item {i}: specimen_id={specimen_id}, factor={factors_str[:50] if factors_str else 'N/A'}...")
                # Create SkeletonItemHash object
                item_with_hash = SkeletonItemHash(
                    specimen_id=specimen_id,
                    **{k: v for k, v in item.model_dump().items() if k != "specimen_id"},
                )
                skeletonhash.append(item_with_hash)

            seen_features = set()
            skeletonhash_dedup = []
            for item in skeletonhash:
                if item.data_features not in seen_features:
                    seen_features.add(item.data_features)
                    skeletonhash_dedup.append(item)
            skeletonhash = skeletonhash_dedup

            print(f"Skeleton extraction complete, {len(skeletonhash)} samples found (after dedup)")
            print(f"[DEBUG] skeletonhash list length: {len(skeletonhash)}")

            # Save skeleton result to JSON
            skeleton_error_message = None
            if len(skeletonhash) == 0:
                skeleton_error_message = (
                    "Skeleton extraction returned an empty list. "
                    "LLM call likely succeeded but did not extract any samples."
                )

            result_dict = {
                "skeleton": [item.model_dump(mode='json') for item in skeletonhash],
                "error_message": skeleton_error_message,
                "skeleton_cot": COT_content,
            }
            if len(skeletonhash) == 0:
                result_dict["next_step"] = "terminate"
            print(f"[DEBUG] result_dict['skeleton'] length: {len(result_dict['skeleton'])}")
            _save_node_result("01_skeleton", result_dict)

            return result_dict

    except Exception as e:
        import traceback
        print(f"Skeleton extraction failed: {str(e)}")
        traceback.print_exc()
        return {
            "skeleton": [],
            "skeleton_cot": None,
            "error_message": f"Skeleton extraction failed: {str(e)}",
            "next_step": "terminate",
        }


def _extract_single_material_dim(material_name, differentiation_factors, material_type, raw_text, llm, lang="en", material_user_goal=None, material_direct_goal=None, prompt_config=None):
    """Extract dimension info for single material in parallel"""
    if llm is None:
        raise ValueError("LLM is not initialized")

    prompt_text = get_material_dimension_prompt(
        material_name,
        material_type,
        differentiation_factors,
        raw_text=_prompt_source_text_or_none(raw_text),
        lang=lang,  # Pass language parameter
        material_user_goal=material_user_goal,
        material_direct_goal=material_direct_goal,
        prompt_config=prompt_config,
    )
    prompt = _prepare_prompt_input(prompt_text, raw_text)
    material_model = create_material_dimension_item_model(material_user_goal, material_direct_goal=material_direct_goal, prompt_config=prompt_config)

    try:
        validated_data, _, validation_error = validate_llm_response(
            prompt=prompt,
            data_model=material_model,
            llm=llm,
            n_retry=5,
            workflow_stage=f"extract_global_dim/material[{material_type}:{material_name}]",
        )

        if validation_error:
            print(f"  Validation failed for {material_name}: {validation_error}")
            return material_model(material_name=material_name, material_type=material_type)

        # Handle case where LLM returns a list instead of single object
        if isinstance(validated_data, list):
            if len(validated_data) > 0:
                validated_data = validated_data[0]
            else:
                validated_data = None

        if validated_data is None:
            print(f"  No valid data extracted for {material_name}")
            return material_model(material_name=material_name, material_type=material_type)

        print(f"  Extraction complete for {material_name}, material_type: {material_type}")
        item_payload = _item_to_dict(validated_data)
        item_payload["material_name"] = material_name
        item_payload["material_type"] = material_type
        return material_model(**item_payload)
    except Exception as e:
        print(f"  Extraction failed for {differentiation_factors}: {str(e)}")
        return material_model(material_name=material_name, material_type=material_type)


def _get_specimen_id_str(factor: Any) -> str:
    """Helper to ensure stable hashing for complex factor types."""
    if isinstance(factor, str):
        return factor
    return json.dumps(factor, sort_keys=True)


def _post_process_skeleton_dicts(item_dicts: List[Dict[str, Any]]) -> List[SkeletonItemHash]:
    """Convert raw dicts into SkeletonItemHash with schema validation, hashing, and dedup."""
    final_skeleton_hashed = []
    for item_dict in item_dicts:
        try:
            # IDs are program-owned; do not accept obsolete scenario fields.
            skeleton_item = SkeletonItem(**{
                key: value for key, value in item_dict.items() if key != "specimen_id"
            })
            specimen_id_str = _get_specimen_id_str(skeleton_item.data_features)
            specimen_id = str(abs(hash(specimen_id_str)))

            item_with_hash = SkeletonItemHash(specimen_id=specimen_id, **{
                k: v for k, v in skeleton_item.model_dump().items() if k != "specimen_id"
            })
            final_skeleton_hashed.append(item_with_hash)
        except Exception as e:
            print(f"  Failed to process item: {str(e)}, skipping: {item_dict}")
            continue

    # Deduplicate by data_features
    seen_features = set()
    final_skeleton_dedup = []
    for item in final_skeleton_hashed:
        if item.data_features not in seen_features:
            seen_features.add(item.data_features)
            final_skeleton_dedup.append(item)

    return final_skeleton_dedup


def _skeleton_item_key(item: Any) -> Optional[str]:
    """Identity used to match Inspector deltas against the current snapshot."""
    if isinstance(item, dict):
        specimen_id = item.get("specimen_id")
        if specimen_id:
            return f"id:{specimen_id}"
        features = item.get("data_features")
        return f"df:{features}" if features else None
    specimen_id = getattr(item, "specimen_id", None)
    if specimen_id:
        return f"id:{specimen_id}"
    features = getattr(item, "data_features", None)
    return f"df:{features}" if features else None


def _as_skeleton_dict(item: Any) -> Dict[str, Any]:
    return item.model_dump(mode="json") if hasattr(item, "model_dump") else dict(item)


def _merge_skeleton_delta(
    current_items: List[Any],
    correct_items: List[Dict[str, Any]],
    missing_items: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Merge an Inspector delta into the current snapshot.

    ``correct_items`` and ``missing_items`` describe only the affected entries;
    they must never replace the whole skeleton.  Corrections overwrite the entry
    they refer to, missing entries are appended when still absent.
    """
    merged = [_as_skeleton_dict(item) for item in (current_items or [])]

    index: Dict[str, int] = {}
    for position, item in enumerate(merged):
        key = _skeleton_item_key(item)
        if key is not None:
            index.setdefault(key, position)

    for corrected in correct_items or []:
        key = _skeleton_item_key(corrected)
        position = index.get(key) if key is not None else None
        if position is not None:
            merged[position] = dict(corrected)
        else:
            merged.append(dict(corrected))
            if key is not None:
                index.setdefault(key, len(merged) - 1)

    for missing in missing_items or []:
        key = _skeleton_item_key(missing)
        if key is not None and key in index:
            continue
        merged.append(dict(missing))
        if key is not None:
            index[key] = len(merged) - 1

    return merged


def _build_next_skeleton_items(
    correct_items: List[Dict[str, Any]],
    missing_items: List[Dict[str, Any]],
    corrected_full_snapshot: Optional[List[Dict[str, Any]]] = None,
    current_items: Optional[List[Any]] = None,
) -> List[SkeletonItemHash]:
    """Build the next skeleton without mixing snapshot and delta semantics.

    The Corrector prompt returns a complete corrected skeleton.  When that
    snapshot is available it replaces the current one.  The Inspector's
    correct/missing lists are only a DELTA: they are merged into the current
    snapshot so untouched entries survive.  Treating that delta as a full
    replacement used to collapse a whole skeleton into a handful of entries.
    """
    if corrected_full_snapshot:
        return _post_process_skeleton_dicts(corrected_full_snapshot)

    merged = _merge_skeleton_delta(current_items or [], correct_items, missing_items)
    return _post_process_skeleton_dicts(merged)


def check_skeleton_node(
    state: ExtractionWorkflowState,
    llm,
    pass_skeleton_cot_to_inspector: bool = True,
    pass_skeleton_cot_to_corrector: bool = True,
) -> Dict[str, Any]:
    """
    Skeleton check node with Inspector-Corrector loop.
    Loop: Inspector checks -> if not passed, Corrector fixes -> re-check.
    Max 3 cycles.
    """
    print("=" * 60)
    print("[Step 1.5] Skeleton Check (Inspector-Corrector Loop)")
    print("=" * 60)

    if len(state.skeleton) == 0:
        return {
            "skeleton": state.skeleton,
            "error_message": "Skeleton is empty, no samples found",
            "extraction_completed": True,
            "next_step": "terminate"
        }

    try:
        if llm is None:
            raise ValueError("LLM is not initialized")

        from layered_models import SkeletonCheckItem

        lang = getattr(state, 'lang', 'en')
        max_cycles = 3

        # Current skeleton starts from state.skeleton
        current_skeleton_items = state.skeleton
        skeleton_cot = state.skeleton_cot  # Optional[str]
        inspector_skeleton_cot = skeleton_cot if pass_skeleton_cot_to_inspector else ""
        corrector_skeleton_cot = skeleton_cot if pass_skeleton_cot_to_corrector else ""
        print(
            "[Skeleton COT input] "
            f"Inspector={'ON' if pass_skeleton_cot_to_inspector else 'OFF'}, "
            f"Corrector={'ON' if pass_skeleton_cot_to_corrector else 'OFF'}"
        )
        all_cycles_data = []
        warnings: List[str] = []

        for cycle in range(1, max_cycles + 1):
            print("=" * 60)
            print(f"[Cycle {cycle}/{max_cycles}] Inspector Pass (Lang: {lang.upper()})")
            print("=" * 60)

            # --- INSPECTOR: check current skeleton ---
            skeleton_json = json.dumps(
                [item.model_dump(mode='json') for item in current_skeleton_items],
                ensure_ascii=False, indent=2
            )
            diff_factors_example = json.dumps(
                current_skeleton_items[0].data_features if current_skeleton_items else "",
                ensure_ascii=False
            )

            prompt_text = get_skeleton_check_prompt(
                skeleton_json=skeleton_json,
                skeleton_cot=inspector_skeleton_cot,
                source_text=_prompt_source_text_or_none(state.raw_text),
                diff_factors_example=diff_factors_example,
                lang=lang,
                sample_user_goal=_get_sample_user_goal(state),
                sample_direct_goal=_get_sample_direct_goal(state),
                prompt_config=state.prompt_config,
            )
            prompt = _prepare_prompt_input(prompt_text, state.raw_text)

            print(f"Calling Inspector LLM (cycle {cycle})...")
            check_result, _, validation_error = validate_llm_response(
                prompt=prompt,
                data_model=create_skeleton_check_model(state.prompt_config),
                llm=llm,
                n_retry=3,
                workflow_stage=f"check_skeleton/inspector_cycle_{cycle}",
            )

            if validation_error:
                print(f"Inspector validation failed on cycle {cycle}: {validation_error}")
                # Fall back to returning current skeleton
                break

            cycle_data = {
                "cycle": cycle,
                "check_passed": check_result.check_passed,
                "problem_description": check_result.problem_description,
                "corrected_count": len(check_result.corrected_results or []),
                "false_count": len(check_result.false_results or []),
                "missing_count": len(check_result.missing_items or []),
                "duplicate_count": len(check_result.duplicate_items or []),
            }
            all_cycles_data.append(cycle_data)

            if check_result.check_passed:
                print(f"Inspector check PASSED on cycle {cycle}. No correction needed.")
                final_items_as_dicts = check_result.corrected_results or []
                if not final_items_as_dicts:
                    final_items_as_dicts = [item.model_dump(mode='json') for item in current_skeleton_items]

                final_skeleton_hashed = _post_process_skeleton_dicts(final_items_as_dicts)

                print("=" * 60)
                print(f"Skeleton check PASSED after {cycle} cycle(s). {len(final_skeleton_hashed)} records.")

                result_dict = {
                    "skeleton": [item.model_dump(mode='json') for item in final_skeleton_hashed],
                    "error_message": None,
                    "check_passed": True,
                    "corrected": cycle > 1,
                    "cycles": cycle,
                    "cycle_details": all_cycles_data,
                    "warnings": warnings,
                }
                _save_node_result("02_skeleton_check", result_dict)
                return result_dict

            # --- CHECK FAILED: need correction ---
            problem_desc = check_result.problem_description or "No specific reason provided."
            print(f"Inspector found issues (cycle {cycle}): {problem_desc}")

            correct_items_data = check_result.corrected_results or []
            false_items_data = check_result.false_results or []
            missing_items_data = check_result.missing_items or []

            if not false_items_data:
                print(
                    f"Cycle {cycle}: Check failed but no false results. "
                    f"Applying {len(missing_items_data)} missing item(s) to the current snapshot."
                )
                snapshot_before = list(current_skeleton_items)
                count_before = len(snapshot_before)
                if correct_items_data or missing_items_data:
                    current_skeleton_items = _build_next_skeleton_items(
                        correct_items_data,
                        missing_items_data,
                        current_items=snapshot_before,
                    )
                count_after = len(current_skeleton_items)
                print(
                    f"Cycle {cycle} missing-only update produced "
                    f"{count_after} item(s) (was {count_before})."
                )
                if count_after < count_before:
                    warning = (
                        f"Cycle {cycle}: Inspector delta would shrink the skeleton "
                        f"({count_before} -> {count_after}); kept the previous snapshot."
                    )
                    print(f"[GUARD] {warning}")
                    warnings.append(warning)
                    current_skeleton_items = snapshot_before
                    break
                # Re-run the Inspector so additions are validated instead of
                # returning a stale pre-update snapshot.
                continue

            # --- CORRECTOR: fix false items ---
            print("=" * 60)
            print(f"[Cycle {cycle}] Corrector Pass - fixing {len(false_items_data)} item(s)")
            print("=" * 60)

            _save_node_result(
                f"02_skeleton_false_items_cycle{cycle}",
                {"false_items": false_items_data, "problem_description": problem_desc}
            )

            correction_prompt_text = get_skeleton_correction_prompt(
                source_text=_prompt_source_text_or_none(state.raw_text),
                false_items_data=false_items_data,
                problem_desc=problem_desc,
                skeleton_json=skeleton_json,
                skeleton_cot=corrector_skeleton_cot,
                inspection_data=check_result.model_dump(mode='json'),
                lang=lang,
                prompt_config=state.prompt_config,
                sample_user_goal=_get_sample_user_goal(state),
                sample_direct_goal=_get_sample_direct_goal(state),
            )
            correction_prompt = _prepare_prompt_input(correction_prompt_text, state.raw_text)

            corrector_result, _, correction_error = validate_llm_response(
                prompt=correction_prompt,
                data_model=create_skeleton_table(state.prompt_config),
                llm=llm,
                n_retry=3,
                workflow_stage=f"check_skeleton/corrector_cycle_{cycle}",
            )

            corrected_full_snapshot = None
            if correction_error:
                print(
                    f"Corrector failed on cycle {cycle}: {correction_error}. "
                    "Falling back to Inspector correct and missing items."
                )
            else:
                # The Corrector contract is a COMPLETE corrected skeleton,
                # not a list of delta items.
                if isinstance(corrector_result, list):
                    corrected_full_snapshot = [
                        item.model_dump(mode='json') if hasattr(item, 'model_dump') else item
                        for item in corrector_result
                    ]
                else:
                    corrected_full_snapshot = (
                        corrector_result.corrected_results
                        if hasattr(corrector_result, 'corrected_results')
                        else []
                    )
                print(
                    f"Corrector returned a full snapshot with "
                    f"{len(corrected_full_snapshot)} item(s)."
                )
                _save_node_result(
                    f"02_skeleton_corrected_items_cycle{cycle}",
                    {"corrected_items": corrected_full_snapshot}
                )

            # A successful Corrector snapshot replaces the Inspector lists.
            # Only the failure path uses correct+missing as a fallback delta.
            count_before_correction = len(current_skeleton_items)
            current_skeleton_items = _build_next_skeleton_items(
                correct_items_data,
                missing_items_data,
                corrected_full_snapshot=corrected_full_snapshot,
                current_items=current_skeleton_items,
            )
            print(f"Cycle {cycle} complete. Assembled {len(current_skeleton_items)} item(s) for next check.")
            if len(current_skeleton_items) < count_before_correction:
                warning = (
                    f"Cycle {cycle}: skeleton shrank after correction "
                    f"({count_before_correction} -> {len(current_skeleton_items)}); "
                    f"verify the Corrector snapshot is complete."
                )
                print(f"[WARN] {warning}")
                warnings.append(warning)

        # --- Loop exhausted or broken ---
        print("=" * 60)
        print(f"Skeleton check loop ended. Max cycles={max_cycles}, ran {len(all_cycles_data)} cycle(s).")

        final_skeleton_hashed = current_skeleton_items

        result_dict = {
            "skeleton": [item.model_dump(mode='json') for item in final_skeleton_hashed],
            "error_message": None,
            "check_passed": False,
            "corrected": len(all_cycles_data) > 0,
            "cycles": len(all_cycles_data),
            "cycle_details": all_cycles_data,
            "warnings": warnings,
        }
        _save_node_result("02_skeleton_check", result_dict)
        return result_dict

    except Exception as e:
        print(f"Skeleton check failed: {str(e)}")
        result_dict = {
            "skeleton": [item.model_dump(mode='json') for item in state.skeleton] if state.skeleton else [],
            "error_message": f"Skeleton check exception: {str(e)}"
        }
        _save_node_result("02_skeleton_check", result_dict)
        return result_dict


def _material_references(item, prompt_config):
    """Only explicit configured material references participate in association."""
    allowed = {role.key for role in prompt_config.material_roles}
    references = [ref.model_dump() for ref in item.materials]
    for ref in references:
        if ref["role"] not in allowed:
            raise ValueError(f"Material role is not configured: {ref['role']}")
    return references


def _material_key(ref):
    return (ref["name"], ref["role"], ref.get("state") or "")


def _material_entity_id(key):
    # Stable within/across runs for this document's name/role/state identity.
    return "MAT_" + hashlib.sha256(json.dumps(key, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def extract_global_dim_node(state: ExtractionWorkflowState, llm) -> Dict[str, Any]:
    """
    Node 2: Extract global dimension table
    Extract chemical composition and mechanical properties for all configured material roles in parallel
    """
    print("=" * 60)
    print("[Step 2] Extracting Global Dimension Table - Material Properties")
    print("=" * 60)

    # Debug: check if llm is passed
    print(f"[DEBUG] llm is None: {llm is None}")

    # Get language from state (set by extract_skeleton_node)
    lang = getattr(state, 'lang', 'en')
    material_user_goal = _get_material_user_goal(state)
    material_direct_goal = _get_material_direct_goal(state)
    material_hash_model = create_material_dimension_item_model(material_user_goal, include_specimen_id=True, material_direct_goal=material_direct_goal, prompt_config=state.prompt_config)
    print(f"[DEBUG] Using language: {lang.upper()}")

    if state.skeleton is None:
        return {
            "material_dimensions": [],
            "error_message": "Skeleton is empty, cannot extract dimension table"
        }

    try:
        # Step 1: Identify unique materials to reduce redundant extractions
        unique_materials_to_extract = {}  # Using a dict to store unique materials
        for item in state.skeleton:
            for ref in _material_references(item, state.prompt_config):
                key = _material_key(ref)
                # Material identity/state anchors this stage. Specimen methods and
                # data_features must not narrow the material-property targets.
                unique_materials_to_extract.setdefault(key, ref)
        
        print(f"Found {len(unique_materials_to_extract)} unique materials to extract.")
        if unique_materials_to_extract:
            preview = list(unique_materials_to_extract.keys())[:20]
            print(f"[DEBUG] Material extraction keys preview: {preview}")

        # Step 2: Extract properties for unique materials in parallel
        total_tasks = len(unique_materials_to_extract)
        if total_tasks == 0:
            return { "material_dimensions": [], "error_message": "No materials found to extract."}

        print(f"Starting {total_tasks} threads for parallel material dimension extraction...")
        
        material_properties_cache = {} # Cache for extracted properties
        max_concurrent = min(10, total_tasks)

        with ThreadPoolExecutor(max_workers=max_concurrent) as executor:
            futures = {
                executor.submit(
                    _extract_single_material_dim, 
                    material_name,
                    json.dumps(material_ref, ensure_ascii=False),
                    material_type, 
                    state.raw_text, 
                    llm,
                    lang,  # Pass language parameter
                    material_user_goal,
                    material_direct_goal,
                    state.prompt_config,
                ): (material_name, material_type, material_state)
                for (material_name, material_type, material_state), material_ref in unique_materials_to_extract.items()
            }

            for future in as_completed(futures):
                key = futures[future]
                material_name, material_type, material_state = key
                try:
                    properties = future.result()
                    material_properties_cache[key] = properties
                    print(f"  Extraction complete for [{material_type}] {material_name}")
                except Exception as e:
                    print(f"  Extraction failed for [{material_type}] {material_name}: {str(e)}")

        # Step 3: Map cached properties back to each skeleton item to build the final list
        material_dims_hash = []
        for item in state.skeleton:
            seen = set()
            for ref in _material_references(item, state.prompt_config):
                key = _material_key(ref)
                if key in material_properties_cache and key not in seen:
                    seen.add(key)
                    property_payload = _item_to_dict(material_properties_cache[key])
                    property_payload.update(specimen_id=item.specimen_id,
                                            entity_id=_material_entity_id(key), material_state=key[2])
                    material_dims_hash.append(material_hash_model(**property_payload))

        print(f"Global dimension mapping complete, total items created: {len(material_dims_hash)}")

        result_dict = {
            "material_dimensions": [item.model_dump(mode='json') for item in material_dims_hash],
            "error_message": None
        }
        _save_node_result("03_material_dimension", result_dict)

        return result_dict

    except Exception as e:
        print(f"Global dimension extraction failed: {str(e)}")
        result_dict = {
            "material_dimensions": [],
            "error_message": f"Global dimension extraction failed: {str(e)}"
        }
        _save_node_result("03_material_dimension", result_dict)
        return result_dict


def _extract_single_sample_fact(
    skeleton_item,
    raw_text,
    llm,
    lang="en",
    sample_user_goal=None,
    sample_direct_goal=None,
    workflow_stage="extract_fact_table/sample",
    prompt_config=None,
):
    """Extract processing params and sample-goal performance data for one sample."""
    if llm is None:
        raise ValueError("LLM is not initialized,in _extract_single_sample_fact")

    try:
        prompt_text = get_sample_fact_prompt(
            skeleton_item,
            raw_text=_prompt_source_text_or_none(raw_text),
            lang=lang,
            sample_user_goal=sample_user_goal,
            sample_direct_goal=sample_direct_goal,
            prompt_config=prompt_config,
        )
        prompt = _prepare_prompt_input(prompt_text, raw_text)
        sample_fact_model = create_sample_fact_item_model(sample_user_goal, sample_direct_goal=sample_direct_goal)

        print("  [DEBUG] Prompt created for sample", flush=True)
        print(
            f"  [DEBUG] Skeleton data: materials={skeleton_item.materials}, "
            f"processing_method={skeleton_item.processing_method}, data_features={skeleton_item.data_features}",
            flush=True,
        )
        print("  [DEBUG] Starting extraction for sample", flush=True)

        validated_data, _, validation_error = validate_llm_response(
            prompt=prompt,
            data_model=sample_fact_model,
            llm=llm,
            n_retry=5,
            workflow_stage=workflow_stage,
        )
        if validation_error:
            print(f"  Sample validation failed: {validation_error}")
            return _empty_sample_fact(sample_user_goal, sample_direct_goal)

        if isinstance(validated_data, list):
            validated_data = validated_data[0] if validated_data else None

        return validated_data or _empty_sample_fact(sample_user_goal, sample_direct_goal)

    except Exception as e:
        import traceback

        print(f"  Sample extraction failed: {str(e)}", flush=True)
        traceback.print_exc()
        return _empty_sample_fact(sample_user_goal, sample_direct_goal)


def extract_fact_table_node(state: ExtractionWorkflowState, llm) -> Dict[str, Any]:
    """
    Node 3: Extract sample fact table
    Extract processing params and test performance for all samples in parallel
    """
    print("=" * 60)
    print("[Step 3] Extracting Sample Fact Table - Processing Params and Test Performance")
    print("=" * 60)

    # Get language from state (set by extract_skeleton_node)
    lang = getattr(state, 'lang', 'en')
    sample_user_goal = _get_sample_user_goal(state)
    sample_direct_goal = _get_sample_direct_goal(state)
    sample_hash_model = create_sample_fact_item_model(sample_user_goal, include_specimen_id=True, sample_direct_goal=sample_direct_goal)
    print(f"[DEBUG] Using language: {lang.upper()}")

    if llm is None:
        raise ValueError("LLM is not initialized")
    try:
        # Now skeleton is directly List[SkeletonItem]
        samples_list = state.skeleton
        task_count = len(samples_list)


        print(f"Starting {task_count} threads for parallel sample fact extraction...")
        if task_count == 0:
            result_dict = {
                "sample_facts": [],
                "error_message": (
                    "No skeleton samples available for sample-fact extraction. "
                    "This usually means the skeleton stage returned no samples."
                ),
            }
            _save_node_result("04_sample_fact", result_dict)
            return result_dict

        samples = []

        # Limit max workers to avoid API rate limiting (429 errors)
        max_concurrent = min(5, task_count)  # Max 5 concurrent requests

        with ThreadPoolExecutor(max_workers=max_concurrent) as executor:
            futures = {}
            for sample_index, item in enumerate(samples_list, start=1):
                # Convert list to string before hashing
                factors_str = item.data_features
                specimen_id_str = abs(hash(factors_str))
                workflow_stage = (
                    f"extract_fact_table/sample_{sample_index}[specimen_id:{specimen_id_str}]"
                )
                future = executor.submit(
                    _extract_single_sample_fact,
                    item,
                    state.raw_text,
                    llm,
                    lang,
                    sample_user_goal,
                    sample_direct_goal,
                    workflow_stage,
                    state.prompt_config,
                )
                futures[future] = (specimen_id_str, item.data_features)

            # Collect results
            for future in as_completed(futures):
                specimen_id_str, data_diff_factors = futures[future]
                specimen_id = str(specimen_id_str)
                try:
                    single_item = future.result()
                    item_payload = _item_to_dict(single_item)
                    item_payload["specimen_id"] = specimen_id
                    item_with_hash = sample_hash_model(**item_payload)
                    samples.append(item_with_hash)
                    print(f"  - Sample {specimen_id} extraction complete")
                except Exception as e:
                    print(f"  - Sample {specimen_id} extraction failed: {str(e)}")

        # Now sample_facts is directly List[SampleFactItem]
        print(f"Sample fact extraction complete, {len(samples)} samples")

        result_dict = {
            "sample_facts": [item.model_dump(mode='json') for item in samples],
            "error_message": None
        }
        _save_node_result("04_sample_fact", result_dict)

        return result_dict

    except Exception as e:
        print(f"Sample fact extraction failed: {str(e)}")
        result_dict = {
            "sample_facts": [],
            "error_message": f"Sample fact extraction failed: {str(e)}"
        }
        _save_node_result("04_sample_fact", result_dict)
        return result_dict


def join_and_critic_node(state: ExtractionWorkflowState, llm) -> Dict[str, Any]:
    """
    Node 4: Data Merge and Critic Validation
    Merge skeleton, global dimension, sample fact table together, and perform physics logic validation
    """
    print("=" * 60)
    print("[Step 4] Data Merge and Validation")
    print("=" * 60)

    # Updated to use new model structure
    # skeleton is List[SkeletonItem], material_dimensions is List[MaterialDimensionItem], sample_facts is List[SampleFactItem]
    try:
        sample_user_goal = _get_sample_user_goal(state)
        sample_direct_goal = _get_sample_direct_goal(state)
        deep_result_model = create_deep_result_item_model(sample_user_goal, sample_direct_goal=sample_direct_goal)
        # Preserve every configured role/entity; do not collapse to one item per role.
        material_entity_map = {}
        for item in state.material_dimensions:
            specimen_id = _get_value(item, "specimen_id")
            material_entity_map.setdefault(specimen_id, []).append(_item_to_dict(item))

        # Build specimen_id to fact mapping
        fact_map = {}
        for item in state.sample_facts:
            specimen_id = _get_value(item, "specimen_id")
            fact_map[specimen_id] = item

        # Merge data
        deep_results = []
        errors = []

        # Now skeleton is List[SkeletonItem], each has specimen_id
        for skeleton_item in state.skeleton:
            # Get specimen_id from skeleton_item
            specimen_id = skeleton_item.specimen_id

            # Get corresponding fact item by specimen_id
            fact_item = fact_map.get(specimen_id) if specimen_id else None
            fact_payload = _item_to_dict(fact_item)
            goal_payload = {
                field_name: fact_payload.get(field_name)
                for field_name in get_sample_user_goal_field_names(sample_user_goal, sample_direct_goal)
                if fact_payload.get(field_name) is not None
            }

            deep_payload = {
                **skeleton_item.model_dump(mode="json"),
                "specimen_id": specimen_id,
                "data_features": skeleton_item.data_features if skeleton_item.data_features else "",
                "processing_params": fact_payload.get("processing_params", []),
                "test_method": fact_payload.get("test_method"),
                "test_target": fact_payload.get("test_target"),
                "performance_result_source": fact_payload.get("performance_result_source"),
                **goal_payload,
                "materials": [
                    {**ref, "entity_id": _material_entity_id(_material_key(ref))}
                    for ref in _material_references(skeleton_item, state.prompt_config)
                ],
                "material_entities": material_entity_map.get(specimen_id, []),
            }
            deep_item = deep_result_model(**deep_payload)

            # Critic validation - physics logic check
            if fact_item and (
                ("tensile_strength_value" in goal_payload and "yield_strength_value" in goal_payload)
                or ("tensile_strength" in goal_payload and "yield_strength" in goal_payload)
            ):
                tensile_str = goal_payload.get("tensile_strength_value") or goal_payload.get("tensile_strength")
                yield_str = goal_payload.get("yield_strength_value") or goal_payload.get("yield_strength")

                # Extract values for comparison
                tensile_val = _extract_numeric_value(tensile_str)
                yield_val = _extract_numeric_value(yield_str)

                if tensile_val is not None and yield_val is not None:
                    if yield_val >= tensile_val:
                        error = f"Sample {specimen_id}: yield strength({yield_str}) >= tensile strength({tensile_str}), violates physics!"
                        errors.append(error)
                        print(f"  Validation warning: {error}")

            deep_results.append(deep_item)

        # Now final_result is directly List[DeepNestedResultItem]
        print(f"\nData merge complete, {len(deep_results)} records")
        if errors:
            print(f"Validation found issues: {len(errors)}")
        else:
            print("Validation passed, no physics logic errors")

        result_dict = {
            "final_result": [_item_to_dict(item) for item in deep_results],
            "error_message": None,
            "validation_errors": errors
        }
        # Persist export settings so later JSON-to-table conversion preserves
        # configured roles (including absent ones) and dynamic goal columns.
        _save_node_result("05_deep_result", {
            **result_dict,
            "prompt_config": state.prompt_config.model_dump(mode="json"),
            "material_user_goal": _get_material_user_goal(state),
            "material_direct_goal": _get_material_direct_goal(state),
            "sample_user_goal": sample_user_goal,
            "sample_direct_goal": sample_direct_goal,
        })

        return result_dict

    except Exception as e:
        print(f"Data merge failed: {str(e)}")
        import traceback
        traceback.print_exc()
        result_dict = {
            "final_result": [],
            "error_message": f"Data merge failed: {str(e)}"
        }
        _save_node_result("05_deep_result", result_dict)
        return result_dict
        


def _extract_numeric_value(value_str) -> Optional[float]:
    """Extract numeric value from string"""
    if value_str is None:
        return None
    # If already numeric type, return directly
    if isinstance(value_str, (int, float)):
        return float(value_str)
    # If not string, convert to string
    if not isinstance(value_str, str):
        value_str = str(value_str)
    if not value_str:
        return None
    # Match number (may have units)
    match = re.search(r'([\d.]+)', value_str)
    if match:
        try:
            return float(match.group(1))
        except:
            return None
    return None


# ==================== Workflow Creation ====================

from functools import partial


def create_layered_workflow(
    llm=None,
    json_output_dir: str = None,
    node_llms: Dict[str, Any] = None,
    pass_skeleton_cot_to_inspector: bool = True,
    pass_skeleton_cot_to_corrector: bool = True,
):
    """
    Create layered async workflow

    Args:
        llm: Default large language model instance used when a node-specific
             model is not provided.
        json_output_dir: Optional directory to save JSON files for each node result
        node_llms: Optional mapping for node-specific model instances. Supported
             keys: extract_skeleton, check_skeleton, extract_global_dim,
             extract_fact_table.
        pass_skeleton_cot_to_inspector: Whether the Inspector receives the
             explicit COT produced by skeleton extraction.
        pass_skeleton_cot_to_corrector: Whether the Corrector receives the
             explicit COT produced by skeleton extraction.
    """
    # Set JSON output directory
    if json_output_dir:
        set_json_output_dir(json_output_dir)

    node_llms = node_llms or {}

    def _node_llm(node_name: str):
        return node_llms.get(node_name) or llm

    # Debug: print llm info
    print(f"[DEBUG] create_layered_workflow received llm: {type(llm)}")
    if node_llms:
        node_llm_types = {name: type(model).__name__ for name, model in node_llms.items()}
        print(f"[DEBUG] create_layered_workflow received node_llms: {node_llm_types}")

    # Use partial to bind llm parameter to each node function
    def detect_language_wrapper(state):
        return detect_language_node(state)

    def extract_skeleton_wrapper(state):
        return extract_skeleton_node(state, llm=_node_llm("extract_skeleton"))

    def check_skeleton_wrapper(state):
        return check_skeleton_node(
            state,
            llm=_node_llm("check_skeleton"),
            pass_skeleton_cot_to_inspector=pass_skeleton_cot_to_inspector,
            pass_skeleton_cot_to_corrector=pass_skeleton_cot_to_corrector,
        )

    def extract_global_dim_wrapper(state):
        return extract_global_dim_node(state, llm=_node_llm("extract_global_dim"))

    def extract_fact_table_wrapper(state):
        return extract_fact_table_node(state, llm=_node_llm("extract_fact_table"))

    def join_and_critic_wrapper(state):
        return join_and_critic_node(state, llm=None)

    workflow = StateGraph(ExtractionWorkflowState)

    # Add nodes
    workflow.add_node("detect_language", detect_language_wrapper)        # Step 0: Detect language
    workflow.add_node("extract_skeleton", extract_skeleton_wrapper)      # Step 1: Extract skeleton
    workflow.add_node("check_skeleton", check_skeleton_wrapper)          # Step 1.5: Skeleton check
    workflow.add_node("extract_global_dim", extract_global_dim_wrapper)  # Step 2: Extract global dimension
    workflow.add_node("extract_fact_table", extract_fact_table_wrapper)  # Step 3: Extract sample fact
    workflow.add_node("join_and_critic", join_and_critic_wrapper)        # Step 4: Merge and validate

    def should_continue(state: ExtractionWorkflowState) -> str:
        """Determine whether to continue or terminate based on state"""
        if getattr(state, 'next_step', None) == "terminate":
            return "end"
        return "continue"

    # Set entry point and edges
    workflow.set_entry_point("detect_language")                         # Start with language detection
    workflow.add_edge("detect_language", "extract_skeleton")            # language -> skeleton
    workflow.add_conditional_edges(                                      # skeleton -> check or END
        "extract_skeleton",
        should_continue,
        {
            "continue": "check_skeleton",
            "end": END
        }
    )
    workflow.add_conditional_edges(
        "check_skeleton",
        should_continue,
        {
            "continue": "extract_global_dim",
            "end": END
        }
    )
    workflow.add_edge("extract_global_dim", "extract_fact_table")             # global dimension -> sample fact
    workflow.add_edge("extract_fact_table", "join_and_critic")        # sample fact -> merge validation
    workflow.add_edge("join_and_critic", END)

    return workflow.compile()


# Export
__all__ = [
    "create_layered_workflow",
    "detect_language_node",
    "extract_skeleton_node",
    "check_skeleton_node",
    "extract_global_dim_node",
    "extract_fact_table_node",
    "join_and_critic_node",
]
