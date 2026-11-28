import os

print(os.environ.get("COMPETITIVE_TRANSPILER_SURELY_UNSET_VAR"), os.environ.get("COMPETITIVE_TRANSPILER_SURELY_UNSET_VAR", "fallback"))
print("COMPETITIVE_TRANSPILER_SURELY_UNSET_VAR" in os.environ, "PATH" in os.environ, os.environ.get("PATH") is not None)
print(os.getenv("COMPETITIVE_TRANSPILER_SURELY_UNSET_VAR"), os.getenv("COMPETITIVE_TRANSPILER_SURELY_UNSET_VAR", "dflt"), os.getenv("PATH") is None)
LOCAL = os.environ.get("COMPETITIVE_TRANSPILER_SURELY_UNSET_VAR") == "true"
print(LOCAL, len(os.environ) > 0)
