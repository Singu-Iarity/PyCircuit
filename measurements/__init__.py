import importlib
import pkgutil

BY_NAME = {}
for info in pkgutil.iter_modules(__path__):
    if info.name.startswith("_"):
        continue
    module = importlib.import_module(f"{__name__}.{info.name}")
    BY_NAME[module.NAME] = module