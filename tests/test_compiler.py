import copy
import math
import tempfile
import unittest
from pathlib import Path

from config import CATALOG, ROOT, Recipe, PROJECT_IDS, preset_groups, resolved
from data import catmull_rom, helix_runs, load_structure, sweep


class RecipeTests(unittest.TestCase):
    def test_presets_and_bounded_numbers(self):
        families = [k for group in preset_groups().values() for k in group]
        self.assertEqual(len(families), len(set(families)))
        self.assertTrue(set(families).isdisjoint(PROJECT_IDS))
        for key in [*families, *PROJECT_IDS]:
            recipe = Recipe.load(key)
            self.assertEqual(recipe["id"], key)
        shipped = {key for group in CATALOG["groups"].values() for key in group} | PROJECT_IDS
        for key in shipped:
            recipe = Recipe.load(key)
            for field in ("background", "background_top"):
                color = recipe["stage"].get(field)
                if color and not recipe["render"].get("transparent"):
                    red, green, blue = bytes.fromhex(color[1:])
                    self.assertGreater(.213 * red + .715 * green + .072 * blue, 165, key)
            self.assertNotEqual(recipe["represent"]["ligand"], "HEM")
        for key in ("cover_heme_v1", "heme_section_v1", "cover_halo_v1", "cryo_profile_v1",
                    "studio_material_v1", "cover_sequence_v1", "figure_fold_v1"):
            with self.assertRaises(FileNotFoundError):
                Recipe.load(key)
        for key in PROJECT_IDS:
            self.assertTrue((ROOT / "recipes" / (key + ".json")).is_file())
            self.assertEqual(Recipe.load(ROOT / "recipes" / (key + ".json")), Recipe.load(key))
        r = Recipe.load("hero_v1")
        r["render"]["samples"] = {"value": 8, "min": 4, "max": 16}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "custom.json"
            r.save(path)
            self.assertEqual(resolved(Recipe.load(path))["render"]["samples"], 8)

    def test_invalid_parameters(self):
        recipe = Recipe.load("hero_v1")
        for section, key, value in [
            ("stage", "density", -2),
            ("render", "samples", -1),
            ("render", "engine", "bogus"),
            ("constraints", "allowed_objects", None),
            ("represent", "width", {"value": 3, "min": 1, "max": 2}),
        ]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                r = copy.deepcopy(recipe)
                if value is None:
                    del r[section][key]
                else:
                    r[section][key] = value
                r.validate()


class GeometryTests(unittest.TestCase):
    def test_myoglobin(self):
        s = load_structure(ROOT / "assets/1MBO.pdb", Recipe.load("hero_v1")["data"])
        pts = [a.xyz for a in s.residues.values()]
        self.assertEqual(
            (len(pts), s.chains, len(helix_runs(pts, 5.6))), (153, ("A",), 7)
        )
        self.assertEqual(len([a for a in s.atoms if a.resname == "HEM"]), 43)
        self.assertLess(max(abs(sum(x)) for x in zip(*pts)), 1e-8)
        lines = (ROOT / "assets/1MBO.pdb").read_text().splitlines()
        atoms = [
            l for l in lines if l.startswith(("ATOM  ", "HETATM")) and l[16] in " A"
        ]
        for axis, k in enumerate((30, 38, 46)):
            vals = [float(l[k : k + 8]) for l in atoms]
            for which, op in enumerate((min, max)):
                self.assertAlmostEqual(s.bbox[which][axis] + s.center[axis], op(vals))
        self.assertEqual(catmull_rom(pts, 3)[::3], pts)

    def test_sweep_orientation(self):
        from data import cross, sub, dot

        profile = [(1, 0), (0, 1), (-1, 0), (0, -1)]
        verts, faces = sweep([(0, 0, 0), (0, 0, 2)], [profile, profile])
        for face in faces[:4]:
            a, b, c = [verts[i] for i in face[:3]]
            self.assertGreater(dot(cross(sub(b, a), sub(c, a)), a), 0)
        self.assertTrue(all(math.isfinite(x) for v in verts for x in v))


class AcquisitionTests(unittest.TestCase):
    def test_download_identity_and_atomic_cache(self):
        import io
        from unittest.mock import patch
        from acquire import download

        payload = (ROOT / "assets/1MBO.pdb").read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            with patch(
                "urllib.request.urlopen", return_value=io.BytesIO(payload)
            ) as fetch:
                download("1mbo", cache)
            fetch.assert_called_once_with(
                "https://files.rcsb.org/download/1MBO.pdb", timeout=30
            )
            with patch("urllib.request.urlopen", return_value=io.BytesIO(payload)):
                with self.assertRaisesRegex(ValueError, "header"):
                    download("1ORC", cache)
            self.assertEqual(list(cache.iterdir()), [cache / "1MBO.pdb"])
            self.assertEqual((cache / "1MBO.pdb").read_bytes(), payload)
