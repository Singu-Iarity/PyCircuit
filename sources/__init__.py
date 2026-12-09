import importlib
import pkgutil
from sources._shared import DEFAULTS

BY_NAME = {}
for info in pkgutil.iter_modules(__path__):
    if info.name.startswith("_"):
        continue
    module = importlib.import_module(f"{__name__}.{info.name}")
    for key in DEFAULTS:
        if not hasattr(module, key):
            setattr(module, key, DEFAULTS[key])
    BY_NAME[module.NAME] = module