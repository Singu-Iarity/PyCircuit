import importlib
import pkgutil
from components._shared import DEFAULTS

BY_TYPE = {}
for info in pkgutil.iter_modules(__path__):
    if info.name.startswith("_"):
        continue
    module = importlib.import_module(f"{__name__}.{info.name}")
    for key in DEFAULTS:
        if not hasattr(module, key):
            setattr(module, key, DEFAULTS[key])
    BY_TYPE[module.TYPE] = module