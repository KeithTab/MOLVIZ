"""Check values against the bundled recipe schema vocabulary."""

import json
import math
import re

from molviz.paths import SCHEMAS

SCHEMA = json.loads((SCHEMAS / "recipe.json").read_text(encoding="utf8"))


def check(value, rule, path):
    if "$ref" in rule:
        return check(value, SCHEMA["$defs"][rule["$ref"].split("/")[-1]], path)
    if "oneOf" in rule:
        # Disjoint tagged variants have one useful error path, even in large graphs.
        for tag in ("op", "kind"):
            if isinstance(value, dict) and tag in value:
                for branch in rule["oneOf"]:
                    if branch.get("properties", {}).get(tag, {}).get("enum") == [value[tag]]:
                        return check(value, branch, path)
        errors = []
        for branch in rule["oneOf"]:
            try:
                check(value, branch, path)
            except ValueError as error:
                errors.append(str(error))
        if len(errors) != len(rule["oneOf"]) - 1:
            raise ValueError(
                f"{path}: expected one matching form ({' | '.join(errors)})"
            )
        return
    if "enum" in rule:
        if not any(
            type(value) is type(option) and value == option for option in rule["enum"]
        ):
            raise ValueError(f"{path}: select from {rule['enum']}")
        return
    kind = rule["type"]
    types = {
        "object": (dict,),
        "integer": (int,),
        "number": (int, float),
        "array": (list,),
        "string": (str,),
    }
    if not isinstance(value, types[kind]) or isinstance(value, bool):
        raise ValueError(f"{path}: expected {kind}")
    if kind == "object":
        fields = rule["properties"]
        wrong = (set(value) - fields.keys()) | (set(rule["required"]) - value.keys())
        if wrong:
            raise ValueError(f"{path}: fix extra or missing fields {sorted(wrong)}")
        for key, item in value.items():
            check(item, fields[key], f"{path}.{key}")
        if (
            set(fields) == {"min", "max", "value"}
            and not value["min"] <= value["value"] <= value["max"]
        ):
            raise ValueError(f"{path}: value must lie within declared bounds")
    elif kind == "array":
        if not rule["minItems"] <= len(value) <= rule["maxItems"]:
            raise ValueError(f"{path}: invalid array length")
        if rule.get("uniqueItems") and len(set(map(repr, value))) != len(value):
            raise ValueError(f"{path}: duplicate items")
        for i, item in enumerate(value):
            check(item, rule["items"], f"{path}[{i}]")
    elif kind == "string":
        if (
            not rule.get("minLength", 0)
            <= len(value)
            <= rule.get("maxLength", math.inf)
        ):
            raise ValueError(f"{path}: invalid string length")
        if "pattern" in rule and not re.fullmatch(rule["pattern"], value):
            raise ValueError(f"{path}: invalid format")
    elif not rule["minimum"] <= value <= rule["maximum"]:
        raise ValueError(
            f"{path}: expected {rule['minimum']} through {rule['maximum']}"
        )
