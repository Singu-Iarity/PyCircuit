import importlib
import pkgutil

BY_TYPE = {}
for info in pkgutil.iter_modules(__path__):
    if info.name.startswith("_"):
        continue
    module = importlib.import_module(f"{__name__}.{info.name}")
    BY_TYPE[module.TYPE] = module