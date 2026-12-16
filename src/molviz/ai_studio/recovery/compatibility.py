"""Narrow, recorded source edits for generated Blender programs."""

import ast

from ..validation.policy import parse_program, validate


def _path(node):
    if isinstance(node, ast.Attribute):
        return _path(node.value) + "." + node.attr
    return node.id if isinstance(node, ast.Name) else ""


def _empty_call(node, name):
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == name and not node.args and not node.keywords)


def _bmesh_bindings(tree):
    """Only infer an instance if the module is used with one unambiguous mesh name."""
    modules = {"bmesh"} | {a.asname for n in ast.walk(tree) if isinstance(n, ast.Import)
                           for a in n.names if a.name == "bmesh" and a.asname}
    bindings = {}
    for node in ast.walk(tree):
        if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute)
                and node.value.func.attr == "new" and isinstance(node.value.func.value, ast.Name)):
            alias = node.value.func.value.id
            if alias in modules:
                bindings.setdefault(alias, set()).add(node.targets[0].id)
    return {alias: next(iter(names)) for alias, names in bindings.items() if len(names) == 1}


def adapt_script(code):
    """Resolve known Studio bindings and Blender API mismatches, never execute the input.

    Match complete expressions only. Keep source lines, formatting and comments for
    diagnostics. The result goes through the full policy before it can be built.
    """
    if not any(token in code for token in ("film_transparent", "modifiers", "remove", "dir", "globals", "bmesh")):
        return code, []
    tree = parse_program(code)
    meshes = _bmesh_bindings(tree) if "bmesh" in code else {}
    edits, notes = [], []

    def replace(node, text, note):
        if node.lineno == node.end_lineno:
            edits.append((node.lineno - 1, node.col_offset, node.end_col_offset, text.encode()))
            if note not in notes:
                notes.append(note)

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and _path(node) == "scene.cycles.film_transparent":
            replace(node, "scene.render.film_transparent", "Used Blender's render setting for film transparency.")
        # These supplied names are always present, even for empty selections.
        # No runtime access to dir(), globals() or other introspection is granted.
        if (isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.In)
                and isinstance(node.left, ast.Constant) and node.left.value in
                ("atoms", "ligands", "traces", "bonds", "radius", "locked")
                and _empty_call(node.comparators[0], "dir")):
            replace(node, "True", "Resolved a check for a built-in scene variable.")
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        fn = node.func
        # A BMesh operator needs a live BMesh, not the module or its operators.
        if (isinstance(fn.value, ast.Attribute) and fn.value.attr == "ops"
                and (alias := _path(fn.value.value)) in meshes and len(node.args) == 1
                and _path(node.args[0]) in (alias, alias + ".ops")):
            replace(node.args[0], meshes[alias], "Passed the created BMesh to the mesh operator.")
        if (fn.attr == "free" and isinstance(fn.value, ast.Name) and fn.value.id in meshes
                and not node.args and not node.keywords):
            replace(fn.value, meshes[fn.value.id], "Released the created BMesh instance.")
        if (fn.attr == "get" and _empty_call(fn.value, "globals") and not node.keywords
                and len(node.args) == 2 and isinstance(node.args[0], ast.Constant)
                and node.args[0].value == "locked" and isinstance(node.args[1], ast.Constant)
                and type(node.args[1].value) is bool):
            replace(node, "locked", "Read the supplied camera lock directly.")
        if (_path(fn) == "bpy.data.objects.remove" and "remove_scene_object" not in code
                and node.args and isinstance(node.args[0], ast.Name)):
            replace(fn, "remove_scene_object", "Protected the coordinate archive during object removal.")
        if (fn.attr == "new" and isinstance(fn.value, ast.Attribute) and fn.value.attr == "modifiers"
                and isinstance(fn.value.value, ast.Name) and "metaballs" in code
                and "mesh_for_modifier" not in code):
            kind = node.args[1] if len(node.args) > 1 else next(
                (k.value for k in node.keywords if k.arg == "type"), None)
            if isinstance(kind, ast.Constant) and kind.value in ("DISPLACE", "SUBSURF"):
                obj = fn.value.value
                replace(obj, f"mesh_for_modifier({obj.id})", "Used mesh surfaces for metaball modifiers.")
    if not edits:
        return code, []
    lines = code.encode().splitlines(keepends=True)
    for line, start, end, text in sorted(edits, reverse=True):
        lines[line] = lines[line][:start] + text + lines[line][end:]
    return b"".join(lines).decode(), notes


def _sphere_binding(statements):
    # Match only a standalone add, an immediate object binding and a material assignment.
    # Keep every keyword, the per-atom control flow and the material expression unchanged.
    call, binding, material = statements
    if not (isinstance(call, ast.Expr) and isinstance(call.value, ast.Call)
            and _path(call.value.func) == "bpy.ops.mesh.primitive_uv_sphere_add"
            and not call.value.args and all(kw.arg in {"location", "radius", "segments", "ring_count"}
                                            for kw in call.value.keywords)
            and isinstance(binding, ast.Assign) and len(binding.targets) == 1
            and isinstance(binding.targets[0], ast.Name)
            and _path(binding.value) in {"bpy.context.active_object", "bpy.context.object"}
            and isinstance(material, ast.Expr) and isinstance(material.value, ast.Call)
            and call.end_lineno < binding.lineno and binding.end_lineno < material.lineno):
        return None
    target = binding.targets[0].id
    if _path(material.value.func) == target + ".data.materials.append":
        return target


def _loop_blocks(node, in_loop=False):
    """Only visit statement blocks that execute inside a loop, excluding nested definitions."""
    if isinstance(node, ast.FunctionDef):
        in_loop = False
    if isinstance(node, ast.For):
        in_loop = True
    if in_loop and isinstance(node, (ast.For, ast.If)):
        yield node.body
        if isinstance(node, ast.If):
            yield node.orelse
    for child in ast.iter_child_nodes(node):
        yield from _loop_blocks(child, in_loop)


def _uses_selection(tree):
    # Permit active-object bindings immediately following other primitive operators
    # (e.g. cylinders). Anything else might depend on the last sphere being selected.
    bindings = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == "add_uv_sphere":
            return True
        if isinstance(node, ast.Attribute) and (
                node.attr in {"select_set", "select_get", "selected_objects", "active"}
                or _path(node) == "bpy.ops.object"):
            return True
        block = getattr(node, "body", None)
        if not isinstance(block, list):
            continue
        for call, binding in zip(block, block[1:]):
            if (isinstance(call, ast.Expr) and isinstance(call.value, ast.Call)
                    and _path(call.value.func).startswith("bpy.ops.mesh.primitive_")
                    and isinstance(binding, ast.Assign)):
                bindings.add(binding.value)
    return any(isinstance(node, ast.Attribute) and _path(node) in
               {"bpy.context.object", "bpy.context.active_object"} and node not in bindings
               for node in ast.walk(tree))


def prepare_code(code, atom_count):
    """Validate first. Save the exact executable source, including any local optimization."""
    tree = validate(code)
    if atom_count < 100 or "primitive_uv_sphere_add" not in code:
        return code, 0
    if _uses_selection(tree):
        return code, 0
    lines = code.splitlines(keepends=True)
    count = 0
    for block in _loop_blocks(tree):
        if len(block) < 3:
            continue
        statements = block[-3:]
        if not (target := _sphere_binding(statements)):
            continue
        call, binding, _ = statements
        func = call.value.func
        if func.lineno != func.end_lineno or func.col_offset != call.col_offset:
            continue
        line = lines[func.lineno - 1]
        if line[:func.col_offset].strip():
            continue
        lines[func.lineno - 1] = (line[:func.col_offset] + target + " = add_uv_sphere"
                                  + line[func.end_col_offset:])
        for i in range(binding.lineno - 1, binding.end_lineno):
            lines[i] = "\n"
        count += 1
    if count:
        code = "".join(lines)
        validate(code)
    return code, count
