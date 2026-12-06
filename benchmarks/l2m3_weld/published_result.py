"""Project L2M3's collector output onto the published benchmark JSON."""

def compact_result(data):
    """Remove provenance payloads while preserving the native result structure."""
    if isinstance(data, list):
        return [compact_result(item) for item in data]
    if isinstance(data, dict):
        return {key: compact_result(value) for key, value in data.items() if key != "origin_data"}
    return data
