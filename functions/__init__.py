import importlib
import pkgutil

FUNCTIONS = {}      # name -> (Python function, fewest values, most values or None for no limit)
CONSTANTS = {}      # name -> number
for info in pkgutil.iter_modules(__path__):
    if info.name.startswith("_"):
        continue
    module = importlib.import_module(f"{__name__}.{info.name}")
    for name in getattr(module, "FUNCTIONS", {}):
        if name in FUNCTIONS or name in CONSTANTS:
            raise ImportError(f"functions/{info.name}.py defines '{name}', which another file already defines")
        FUNCTIONS[name] = module.FUNCTIONS[name]
    for name in getattr(module, "CONSTANTS", {}):
        if name in FUNCTIONS or name in CONSTANTS:
            raise ImportError(f"functions/{info.name}.py defines '{name}', which another file already defines")
        CONSTANTS[name] = module.CONSTANTS[name]