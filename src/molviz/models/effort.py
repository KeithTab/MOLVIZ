"""Role-scoped reasoning settings and temporary overrides."""

THINKING_LEVELS = ("low", "high", "max")
EFFORTS = ("none", *THINKING_LEVELS)


def check_effort(provider, value):
    if provider != "deepseek" or value not in EFFORTS:
        raise ValueError("reasoning_effort requires DeepSeek and must be none, low, high or max.")


def with_efforts(config, planner=None, critic=None):
    """Override the next run without changing saved settings, model IDs or key ownership."""
    if not isinstance(config, dict):
        raise ValueError("Supply model settings by role.")
    result = config.copy()
    for role, value in (("planner", planner), ("critic", critic)):
        if value is None:
            continue
        spec = result.get(role)
        if not isinstance(spec, dict):
            raise ValueError(f"Choose a DeepSeek {role} before setting its effort.")
        check_effort(spec.get("provider"), value)
        result[role] = dict(spec, reasoning_effort=value)
    return result
