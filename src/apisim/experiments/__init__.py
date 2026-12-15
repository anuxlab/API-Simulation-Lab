import importlib

MODULES = ["level1_basics", "level2_overload", "level3_distributed", "level4_resilience",
           "level5_optimization", "level6_intelligent", "security", "agentic", "scaling"]


def load():
    for m in MODULES:
        try:
            importlib.import_module(f"apisim.experiments.{m}")
        except ModuleNotFoundError as e:   # allows partial drafts
            if m not in str(e):
                raise
