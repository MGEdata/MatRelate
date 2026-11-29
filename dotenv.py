"""Minimal offline stand-in for python-dotenv (the project venv has no network to install it).

Only the two symbols used by env_utils.py are provided: `load_dotenv(override=...)`
and `dotenv_values()`. Parsing follows the .env subset actually present in this repo.
"""
import os
import re

__all__ = ["load_dotenv", "dotenv_values", "find_dotenv"]


def find_dotenv(filename=".env", raise_error_if_not_found=False, usecwd=False):
    path = os.path.dirname(os.path.abspath(__file__))
    while True:
        cand = os.path.join(path, filename)
        if os.path.isfile(cand):
            return cand
        parent = os.path.dirname(path)
        if parent == path:
            break
        path = parent
    if raise_error_if_not_found:
        raise IOError("File not found")
    return ""


def dotenv_values(dotenv_path=None, stream=None, verbose=False, interpolate=True, encoding="utf-8"):
    if stream is not None:
        text = stream.read()
    else:
        path = dotenv_path or find_dotenv()
        if not path or not os.path.isfile(path):
            return {}
        with open(path, encoding=encoding) as fh:
            text = fh.read()
    values = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.lower().startswith("export "):
            line = line[7:].lstrip()
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        else:
            val = re.split(r"\s+#", val, maxsplit=1)[0].strip()
        values[key] = val
    return values


def load_dotenv(dotenv_path=None, stream=None, verbose=False, override=False, interpolate=True,
                encoding="utf-8"):
    values = dotenv_values(dotenv_path=dotenv_path, stream=stream, verbose=verbose,
                           interpolate=interpolate, encoding=encoding)
    for key, val in values.items():
        if override or key not in os.environ:
            os.environ[key] = val
    return True
