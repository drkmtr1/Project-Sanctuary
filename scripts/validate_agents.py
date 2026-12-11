"""Validate Sanctuary's tracked routing configuration, not client entitlements."""
from pathlib import Path
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[1]
CONFIG = {
    "model": "gpt-6-luna",
    "model_reasoning_effort": "high",
    "agents": {
        "enabled": True,
        "max_concurrent_threads_per_session": 1,
        "default_subagent_model": "gpt-6-luna",
        "default_subagent_reasoning_effort": "high",
    },
}
ROLES = {
    "visual-specialist": ("visual_specialist", "gpt-6.1-terra", "medium"),
    "engineering-specialist": ("engineering_specialist", "gpt-6.2-sol", "medium"),
    "advanced-engineer": ("advanced_engineer", "gpt-6.2-sol", "high"),
    "escalation-specialist": ("escalation_specialist", "gpt-6.3-astra", "medium"),
}
ROLE_KEYS = {"name", "description", "model", "model_reasoning_effort", "developer_instructions"}


def read_toml(path):
    with path.open("rb") as stream:
        return tomllib.load(stream)


def validate(root=ROOT):
    directory = root / ".codex"
    errors = []
    try:
        actual = read_toml(directory / "config.toml")
        if actual != CONFIG or type(actual.get("agents", {}).get("enabled")) is not bool or type(actual.get("agents", {}).get("max_concurrent_threads_per_session")) is not int:
            errors.append("config.toml: unexpected defaults, keys or types")
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        errors.append(f"config.toml: {exc}")
    paths = {p.stem: p for p in (directory / "agents").glob("*.toml")}
    if set(paths) != set(ROLES):
        errors.append("agents/: unexpected or missing role files")
    for filename, expected in ROLES.items():
        try:
            data = read_toml(directory / "agents" / (filename + ".toml"))
            if set(data) != ROLE_KEYS:
                errors.append(f"{filename}: unexpected or missing fields")
            if tuple(data.get(key) for key in ("name", "model", "model_reasoning_effort")) != expected:
                errors.append(f"{filename}: incorrect role/model/effort")
            for key in ("description", "developer_instructions"):
                if not isinstance(data.get(key), str) or not data[key].strip():
                    errors.append(f"{filename}: missing {key}")
        except (OSError, ValueError) as exc:
            errors.append(f"{filename}: {exc}")
    return errors


def main():
    errors = validate()
    if errors:
        print("FAIL: " + "\n".join(errors), file=sys.stderr)
        return 1
    print("PASS: 5 TOML files; expected project defaults and 4 specialist definitions.")
    print("Local Codex runtime, availability, effective speed and usage remain unverified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
