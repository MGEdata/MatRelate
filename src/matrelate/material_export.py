"""Expand arbitrary configured material roles without duplicating specimen rows."""
from copy import deepcopy


def _dict(value):
    return value.model_dump(mode="json") if hasattr(value, "model_dump") else dict(value)


def _identity(item):
    if item.get("entity_id"):
        return (item.get("material_type"), "id", item["entity_id"])
    return (item.get("material_type"), "name", item.get("material_name"),
            item.get("material_state") or "")


def _matches(reference, entity):
    if reference.get("role") != entity.get("material_type"):
        return False
    if reference.get("entity_id") and entity.get("entity_id"):
        return reference["entity_id"] == entity["entity_id"]
    return (reference.get("name") == entity.get("material_name")
            and (reference.get("state") or "") == (entity.get("material_state") or ""))


def _merge_entity(target, incoming):
    """Merge identical repeated associations; refuse conflicting entity properties."""
    for key, value in incoming.items():
        if value is None:
            continue
        if target.get(key) is None:
            target[key] = deepcopy(value)
        elif target[key] != value:
            raise ValueError(f"Conflicting material entity values for {key}: {target.get('entity_id')}")


def _material_records(row, dimensions):
    records = {}
    references = [_dict(ref) for ref in row.get("materials", []) or []]
    # The final nested entities and dimension table may both carry an association.
    # Reconcile both rather than silently selecting one and dropping missing fields.
    entities = [*dimensions, *[_dict(item) for item in row.get("material_entities", []) or []]]
    for entity in entities:
        key = _identity(entity)
        if key not in records:
            records[key] = deepcopy(entity)
        else:
            _merge_entity(records[key], entity)
    ordered = []
    for reference in references:
        matches = [entity for entity in records.values() if _matches(reference, entity)]
        if len(matches) > 1:
            raise ValueError(f"Ambiguous material reference: {reference}")
        if matches:
            entity = matches[0]
        else:
            entity = {
                "specimen_id": row.get("specimen_id"),
                "entity_id": reference.get("entity_id"),
                "material_name": reference.get("name"),
                "material_type": reference.get("role"),
                "material_state": reference.get("state") or "",
            }
            key = _identity(entity)
            if key in records:
                entity = records[key]
            else:
                records[key] = entity
        key = _identity(entity)
        if key not in ordered:
            ordered.append(key)
    ordered.extend(key for key in records if key not in ordered)
    return [records[key] for key in ordered]


def expand_material_columns(rows, material_dimensions, roles, material_fields):
    """Return widened rows and columns in configured role order.

    At least one column group is reserved for every configured role, even if absent.
    More groups are added using the maximum observed entity count per role. Lists
    and dictionaries stay intact for the CSV/Excel serializer. No Cartesian join.
    """
    by_specimen = {}
    for item in material_dimensions:
        item = _dict(item)
        by_specimen.setdefault(item.get("specimen_id"), []).append(item)
    role_keys = [role["key"] if isinstance(role, dict) else role.key for role in roles] if roles is not None else []
    if len(role_keys) != len(set(role_keys)):
        raise ValueError("Duplicate configured material role keys")
    grouped_rows = []
    fields = list(dict.fromkeys(material_fields))
    for row in rows:
        groups = {}
        for entity in _material_records(row, by_specimen.get(row.get("specimen_id"), [])):
            role = entity.get("material_type")
            if not role:
                raise ValueError("Cannot export a material entity without a material_type")
            if role not in role_keys:
                if roles is not None:
                    raise ValueError(f"Unconfigured material role in export: {role}")
                role_keys.append(role)
            groups.setdefault(role, []).append(entity)
            fields.extend(key for key in entity if key not in fields)
        grouped_rows.append(groups)
    counts = {
        role: max(1, max((len(groups.get(role, [])) for groups in grouped_rows), default=0))
        for role in role_keys
    }
    columns = [
        f"{role}_{slot}__{field}"
        for role in role_keys for slot in range(1, counts[role] + 1) for field in fields
    ]
    expanded = []
    for row, groups in zip(rows, grouped_rows):
        output = deepcopy(row)
        if set(output).intersection(columns):
            raise ValueError("A specimen field conflicts with a generated material column")
        for role in role_keys:
            entities = groups.get(role, [])
            for slot in range(1, counts[role] + 1):
                entity = entities[slot - 1] if slot <= len(entities) else {}
                for field in fields:
                    output[f"{role}_{slot}__{field}"] = deepcopy(entity.get(field))
        expanded.append(output)
    return expanded, columns
