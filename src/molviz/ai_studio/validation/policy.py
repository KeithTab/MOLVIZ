"""Early diagnostics for generated code. Linux isolation is the execution boundary."""

import ast
import builtins
import re

MODULES = frozenset("bpy bmesh math mathutils random colorsys itertools functools collections statistics".split())
BUILTINS = """
    abs all any bool bytes bytearray chr complex dict divmod enumerate filter float format
    frozenset hash hex int isinstance issubclass iter len list map max min next ord pow print
    range reversed round set slice sorted str sum tuple type zip
    ArithmeticError AssertionError AttributeError Exception IndexError KeyError LookupError
    NameError OverflowError RuntimeError StopIteration TypeError ValueError ZeroDivisionError
""".split()
BLOCKED = frozenset("""
    exec eval compile open input exit quit globals locals vars dir help memoryview breakpoint
    importlib subprocess os sys pathlib ctypes inspect socket getattribute builtins
    wm app handlers preferences utils context_override driver_add driver_remove
    write_still save_as_mainfile save_mainfile file_select_add open_mainfile read_homefile
    save_render save_as save pack_all load script text_editor console external_data
    module_register unregister_class register_class load_post libraries
    filepath filepath_raw filepath_from_user filepath_from_id base_path
    path_resolve as_pointer path_from_id blend_import blend_data_from_pointer
    execute resource_path script_paths persistent
""".split())
STEP = "\n# --- MOLVIZ revision ---\n"
# A few Chat Completions responses include a standalone closing tool tag.
# Never remove Python, inline text, opening tags or arbitrary XML.
_TRAILER = re.compile(
    r"(?:^|\n)[ \t]*</(?:｜｜DSML｜｜[ \t]*(?:parameter|invoke|function_calls)|｜DSML｜end|ast)>[ \t]*$"
)
_OBJECT_GROUPS = frozenset("object mesh curve surface transform uv geometry node".split())
_BMESH_OPERATORS = frozenset("""
    create_uvsphere create_icosphere create_cone create_circle create_cube create_grid
    translate rotate scale transform spin bridge_loops bevel extrude_discrete_faces
    extrude_face_region extrude_edge_only extrude_vert_indiv inset_region inset_individual
    subdivide_edges subdivide_edgering smooth_vert smooth_laplacian_vert remove_doubles
    recalc_face_normals reverse_faces triangulate join_triangles solidify bisect_plane
    delete duplicate dissolve_edges dissolve_faces dissolve_verts dissolve_limit
    holes_fill contextual_create pointmerge connect_verts weld_verts edgeloop_fill
    grid_fill triangle_fill convex_hull mirror symmetrize
""".split())


def strip_trailer(text):
    stripped = text.strip()
    while match := _TRAILER.search(stripped):
        stripped = stripped[:match.start()].rstrip()
    return stripped


def extract(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("The planner returned no Blender Python.")
    text = strip_trailer(text)
    blocks = re.findall(r"^\x60{3}(?:python3?|py)?[ \t]*\r?\n(.*?)^\x60{3}[ \t]*\r?$",
                        text, flags=re.IGNORECASE | re.MULTILINE | re.DOTALL)
    if len(blocks) > 1:
        raise ValueError("Return a single complete Python script.")
    code = strip_trailer(blocks[0] if blocks else text) + "\n"
    if not code.strip():
        raise ValueError("The planner returned no Blender Python.")
    if len(code.encode()) > 60000 or STEP.strip() in code or "\0" in code:
        raise ValueError("Return a single Python script under 60 KB.")
    return code


def parse_program(code):
    if len(code.encode()) > 60000:
        raise ValueError("Each Blender edit must stay under 60 KB.")
    try:
        tree = ast.parse(code, filename="program.py")
        compile(tree, "program.py", "exec")
    except SyntaxError as error:
        raise ValueError(f"Python syntax error on line {error.lineno}, column {error.offset}. {error.msg}") from None
    except (RecursionError, OverflowError):
        raise ValueError("Reduce nesting or the size of numeric literals.") from None
    return tree


def validate(code):
    tree = parse_program(code)
    bmesh_names = {"bmesh"}
    local_names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            local_names.add(node.id)
        elif isinstance(node, ast.arg):
            local_names.add(node.arg)
        if isinstance(node, ast.Import):
            bmesh_names.update(alias.asname for alias in node.names if alias.name == "bmesh"
                               and alias.asname and alias.asname != "bpy")
    for i, item in enumerate(ast.walk(tree)):
        if i > 18000:
            raise ValueError("Reduce the size of the script.")
        line = getattr(item, "lineno", 1)
        if isinstance(item, (ast.ImportFrom, ast.Import)):
            names = ([item.module] if isinstance(item, ast.ImportFrom) else [a.name for a in item.names])
            if (getattr(item, "level", 0) or any(n not in MODULES for n in names)
                    or any(a.name.startswith("_") or a.name == "*" or a.name in BLOCKED
                           for a in item.names)):
                raise ValueError(f"Line {line} imports an unsupported module. Use {', '.join(sorted(MODULES))}.")
        if isinstance(item, (ast.ClassDef, ast.AsyncFunctionDef, ast.Global, ast.Nonlocal)):
            raise ValueError(f"Line {line} uses an unsupported declaration. Use normal functions.")
        if isinstance(item, ast.Call) and isinstance(item.func, ast.Name) and item.func.id == "dir":
            raise ValueError(f"Line {line} calls dir(). Use the documented scene variables directly.")
        if isinstance(item, (ast.Name, ast.Attribute)):
            name = item.id if isinstance(item, ast.Name) else item.attr
            if isinstance(item, ast.Name) and name in {"dir", "app"} and name in local_names:
                # Common direction and apparent-size variables. Attribute and import
                # checks still prohibit bpy.app, and the dir builtin is unavailable.
                continue
            if name.startswith("__") or name in BLOCKED:
                raise ValueError(f"Line {line} uses restricted name {name[:64]}. Edit Blender scene data only.")
            if isinstance(item, ast.Attribute):
                root = item.value
                if isinstance(root, ast.Attribute) and root.attr == "ops":
                    is_bmesh = isinstance(root.value, ast.Name) and root.value.id in bmesh_names
                    if name not in (_BMESH_OPERATORS if is_bmesh else _OBJECT_GROUPS):
                        raise ValueError(f"Line {line} uses restricted operator {name[:64]}. "
                                         "Use mesh data, add_spheres or add_bonds.")
    return tree


def execute_code(code, variables):
    def load_module(name, globals=None, locals=None, fromlist=(), level=0):
        if name not in MODULES or level:
            raise ImportError("Unavailable module.")
        return builtins.__import__(name, globals, locals, fromlist, level)

    def read_attr(value, name, *default):
        if not isinstance(name, str) or name.startswith("_") or name in BLOCKED:
            raise AttributeError("Restricted attribute.")
        return getattr(value, name, *default)

    permitted = {key: getattr(builtins, key) for key in BUILTINS}
    permitted.update(__import__=load_module, getattr=read_attr,
                     hasattr=lambda value, name: read_attr(value, name, permitted) is not permitted)
    env = dict(variables, __builtins__=permitted)
    exec(compile(validate(code), "program.py", "exec"), env)
