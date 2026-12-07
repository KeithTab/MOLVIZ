import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch

from agent.loop import run_agent
from agent.planner import candidates, fill_recipe, list_recipes, requested_subjects
from agent.provider import LocalModel
from config import ROOT, Recipe, PROJECT_IDS, adapt_to_structure, resolved
from data import _cif_rows, dot, load_structure
from eval.rubric import WEIGHTS
from mining.text import extract, method_source


class CoordinateTests(unittest.TestCase):
    def test_auto_ligand_picks_one_real_instance_and_excludes_water(self):
        template = resolved(Recipe.load("design_site_macro_v1"))
        structure = load_structure(ROOT / "assets/1MBO.pdb", template["data"])
        original = [a for a in structure.atoms if a.resname == "SO4"]
        duplicate = [replace(a, seq=a.seq+1, serial=a.serial+5000) for a in original]
        structure.atoms = duplicate + [a for a in structure.atoms if a.resname != "HEM"]
        effective, _ = adapt_to_structure(template, structure)
        rep = effective["represent"]
        self.assertEqual(rep["ligand"], "SO4")
        self.assertEqual(structure.ligand_atoms("SO4", rep["ligand_atom"]), original)
        self.assertEqual(effective["camera"]["focus_ligand"], "SO4")
        self.assertEqual([a["type"] for a in effective["annotate"]], ["cutaway"])
        template["represent"].update(ligand="SO4", ligand_atom=duplicate[0].serial)
        Recipe(template).validate()
        chosen, _ = adapt_to_structure(template, structure)
        self.assertEqual(chosen["camera"]["focus_ligand"], "SO4")
        self.assertEqual(structure.ligand_atoms("SO4", chosen["represent"]["ligand_atom"]), duplicate)

    def test_unrelated_ligand_and_valid_residue_callout(self):
        template = resolved(Recipe.load("pocket_residue_v1"))
        template = requested_subjects("Label His 93", template)
        template["represent"]["ligand"] = "NAD"
        structure = load_structure(ROOT / "assets/1MBO.pdb", template["data"])
        effective, notes = adapt_to_structure(template, structure)
        self.assertTrue(any("NAD is absent" in n for n in notes))
        self.assertEqual(effective["represent"]["ligand"], "")
        self.assertEqual([a["text"] for a in effective["annotate"]], ["His 93"])

    def test_apo_cut_repositioned_inside_selection(self):
        template = resolved(Recipe.load("design_site_macro_v1"))
        cut = next(a for a in template["annotate"] if a["type"] == "cutaway")
        cut["offset"] = -100
        structure = load_structure(ROOT / "assets/1ORC.pdb", template["data"])
        effective, notes = adapt_to_structure(template, structure)
        moved = next(a for a in effective["annotate"] if a["type"] == "cutaway")
        normal, depth = structure.section_plane(moved, effective)
        projections = [dot(normal, a.xyz) for a in structure.atoms if not a.hetero]
        self.assertAlmostEqual(depth, (min(projections) + max(projections)) / 2)
        self.assertEqual(cut["offset"], -100)
        self.assertTrue(any("cut plane" in n for n in notes))

    def test_mmcif_reference(self):
        spec = dict(Recipe.load("hero_v1")["data"], source="mmcif")
        struct = load_structure(ROOT / "assets/1AKI.cif", spec)
        self.assertEqual(
            (len(struct.residues), len(struct.atoms), struct.chains),
            (129, 1079, ("A",)),
        )

    def test_cif_quoted_reserved_words_and_loop_rows(self):
        t = "data_X\n_other.text\n;\nloop_\n;\nloop_\n_atom_site.id\n_atom_site.name\n1 'loop_' 2\n\"_N\"\n"
        self.assertEqual(
            [r["name"] for _, r in _cif_rows(io.StringIO(t))], ["loop_", "_N"]
        )
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            list(_cif_rows(io.StringIO(t + "3\n")))


class PlannerTests(unittest.TestCase):
    def test_standalone_project_and_basic_intents(self):
        recipes = list_recipes()
        self.assertTrue(PROJECT_IDS <= recipes.keys())
        structure = load_structure(ROOT / "assets/1MBO.pdb", recipes["hero_v1"]["data"])
        for brief, expected in [
            ("用元素配色展示配体", "pocket_cpk_v1"),
            ("Highlight the heme", "pocket_cpk_v1"),
            ("Use a section plane", "biochemistry_section_v1"),
            ("Make a journal cover highlighting the heme", "design_cover_v1"),
            ("为血红素做配体微距", "design_site_macro_v1"),
            ("Use a contact shadow", "chemistry_shadow_v1"),
            ("显示内部折叠", "biochemistry_inner_fold_v1"),
            ("绘制透明底描边的分子", "chemistry_plate_v1"),
            ("为血红素剖面设置独立的切面材质", "biochemistry_section_v1"),
        ]:
            keys = candidates(brief, recipes, structure)
            self.assertEqual(keys[0], expected)
            self.assertEqual(len(set(keys)), len(keys))

    def test_bounds_and_ownership(self):
        r = Recipe.load("hero_v1")
        r["camera"]["lens"] = {"min": 60, "max": 80, "value": 70}
        for edit in [
            {"camera.lens": 90},
            {"constraints.allowed_objects": []},
            {"render.samples": 1},
        ]:
            with self.assertRaises(ValueError):
                fill_recipe(r, edit)
        changed = fill_recipe(r, {"camera.lens": 75})
        self.assertEqual(changed["camera"]["lens"]["value"], 75)
        self.assertEqual(r["camera"]["lens"]["value"], 70)

    def test_vision_transport_sends_png_and_parses_json(self):
        body = {"choices": [{"message": {"content": '{"changes":{}}'}}]}
        data = ROOT / "eval/golden/hero_v1.png"
        with patch(
            "agent.provider.urllib.request.urlopen",
            return_value=io.BytesIO(json.dumps(body).encode()),
        ) as call:
            result = LocalModel("http://localhost:11434/v1", "fixture").ask(
                "Rate this", {}, data
            )
        self.assertEqual(result, {"changes": {}})
        sent = json.loads(call.call_args.args[0].data)
        uri = sent["messages"][1]["content"][1]["image_url"]["url"]
        self.assertTrue(uri.startswith("data:image/png;base64,iVBOR"))

    def test_three_rounds_keep_best_and_validate_edits(self):
        def review(value, change):
            return {
                "dimensions": {
                    key: {"score": value, "reason": "transport fixture"}
                    for key in WEIGHTS
                },
                "changes": {"stage.key_energy": change},
            }

        class Service:
            replies = iter(
                [
                    {"recipe_id": "hero_v1", "changes": {}},
                    review(2, 35),
                    review(3, 40),
                    review(1, 45),
                ]
            )

            def ask(self, *args):
                return next(self.replies)

        def compile_fixture(recipe, path, folder, preview):
            recipe.save(folder / "recipe.json")
            return {"checks": {"residues": 153}}

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("agent.loop.compile_image", side_effect=compile_fixture),
        ):
            work = run_agent("hero 1MBO", None, Path(tmp), 3, Service())
            result = json.loads((work / "run.json").read_text())
            self.assertEqual((result["best_round"], result["score"]), (2, 3))
            self.assertEqual(
                Recipe.load(work / "final/recipe.json")["stage"]["key_energy"], 35
            )
            self.assertEqual(len(list(work.glob("round-*"))), 3)

    def test_absent_target_keeps_requested_style(self):
        recipes = list_recipes()
        structure = load_structure(ROOT / "assets/1ORC.pdb", recipes["hero_v1"]["data"])
        for brief, key in [("highlight heme in 1ORC", "pocket_cpk_v1"),
                           ("配体微距", "design_site_macro_v1"), ("His93 label", "pocket_residue_v1")]:
            self.assertEqual(candidates(brief, recipes, structure)[0], key)
            template = requested_subjects(brief, resolved(Recipe.load(key)))
            effective, notes = adapt_to_structure(template, structure)
            self.assertTrue(notes)
            self.assertIn(template["represent"]["ligand"], ("HEM", "*"))
            self.assertEqual(effective["represent"]["ligand"], "")
            self.assertTrue(all(a["type"] == "cutaway" for a in effective["annotate"]))
            self.assertEqual(template["represent"]["color"], effective["represent"]["color"])
            self.assertEqual(template["stage"], effective["stage"])
            if key == "design_site_macro_v1":
                atom = structure.central_residue()
                self.assertIn(atom, structure.residues.values())
                self.assertEqual(structure.composition_center(effective["represent"]), atom.xyz)
                self.assertEqual(effective["camera"]["site_width"], template["camera"]["site_width"])
            Recipe(effective).validate()
            holo = load_structure(ROOT / "assets/1MBO.pdb", template["data"])
            self.assertEqual(adapt_to_structure(template, holo)[0]["represent"]["ligand"], "HEM")


class MiningTests(unittest.TestCase):
    def test_fields_and_styles(self):
        text = "# View\nChoose ribbon for this fold.\n| camera.lens | 65 |\n```text\ncamera.framing = 0.8\n```"
        steps = extract(text)
        self.assertEqual([s["value"] for s in steps], ["ribbon", 65, 0.8])
        with self.assertRaises(ValueError):
            extract("import os")
        with self.assertRaises(ValueError):
            method_source("https://example.com")


class MapAcquisitionTests(unittest.TestCase):
    def test_emdb_stream_and_cache(self):
        import gzip
        from acquire import download

        original = (ROOT / "assets/myoglobin_model.mrc").read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            with patch(
                "urllib.request.urlopen",
                return_value=io.BytesIO(gzip.compress(original)),
            ) as get:
                download("emd-1234", Path(tmp), "map")
            get.assert_called_once_with(
                "https://ftp.ebi.ac.uk/pub/databases/emdb/structures/EMD-1234/map/emd_1234.map.gz",
                timeout=60,
            )
            self.assertEqual((Path(tmp) / "EMD-1234.mrc").read_bytes(), original)
            with patch(
                "urllib.request.urlopen", return_value=io.BytesIO(gzip.compress(b"bad"))
            ):
                with self.assertRaisesRegex(ValueError, "header"):
                    download("emd-1234", Path(tmp), "map")
            self.assertEqual((Path(tmp) / "EMD-1234.mrc").read_bytes(), original)


class PublishTests(unittest.TestCase):
    def test_preview_replaces_own_final_and_rollback_preserves_generation(self):
        from cli import publish

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "scene.json").write_text('{"image":"render.png"}')
            (out / "render.png").write_text("previous final")
            (out / "preview.png").write_text("previous preview")
            (out / "z-invalid").mkdir()
            with tempfile.TemporaryDirectory(dir=out) as stage:
                stage = Path(stage)
                (stage / "preview.png").write_text("new preview")
                (stage / "z-invalid").write_text("collision")
                with self.assertRaises(ValueError):
                    publish(stage, out)
            self.assertEqual((out / "render.png").read_text(), "previous final")
            self.assertEqual((out / "preview.png").read_text(), "previous preview")
            with tempfile.TemporaryDirectory(dir=out) as stage:
                stage = Path(stage)
                (stage / "scene.json").write_text('{"image":"preview.png"}')
                (stage / "preview.png").write_text("new preview")
                publish(stage, out)
            self.assertFalse((out / "render.png").exists())
            self.assertEqual((out / "preview.png").read_text(), "new preview")
