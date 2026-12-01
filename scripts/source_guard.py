"""Load a trusted local input review script from an explicit absolute path."""
import importlib.util
import os
from pathlib import Path


def load_guard():
    path = Path(os.environ.get('WOHNRADIANT_INPUT_SANITIZER', ''))
    if not path.is_absolute() or not path.is_file():
        raise RuntimeError('Set WOHNRADIANT_INPUT_SANITIZER to the absolute path of a trusted script.')
    spec = importlib.util.spec_from_file_location('trusted_input_sanitizer', path)
    if spec is None or spec.loader is None:
        raise RuntimeError('The trusted input review script could not be loaded.')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
