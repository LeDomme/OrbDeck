"""Visual editor validation and optimistic revision tests."""
import importlib
import json
from copy import deepcopy
from pathlib import Path
import sys
import types
import unittest

PACKAGE = "orbdeck_editor_test"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components/orbdeck")]
sys.modules[PACKAGE] = pkg
editor = importlib.import_module(PACKAGE + ".editor_data")


class EditorTest(unittest.TestCase):
    def test_mixed_widget_roundtrip(self):
        slots = {str(i): editor.normalize_slot({"kind": "disabled"})[0] or {"kind": "disabled"} for i in range(1, 6)}
        forms = [
            {"kind": "weather", "entity_id": "weather.home", "weather_period": "tomorrow"},
            {"kind": "date", "date_language": "de"},
            {"kind": "calendar", "entity_id": "calendar.home", "label": "PRIVATE"},
            {"kind": "sensor", "entity_id": "sensor.print", "icon": "printer", "unit": "%"},
            {"kind": "large", "entity_id": "sensor.power", "unit": "W"},
        ]
        from orbdeck_editor_test.options import slot_form_values
        for i, form in enumerate(forms, 1):
            cfg, error = editor.normalize_slot(form)
            self.assertIsNone(error)
            slots[str(i)] = slot_form_values(cfg)
        options, key = editor.save_layout({}, "default", "Mixed", slots)
        saved = options["scenes"][key]["slots"]
        for i, form in enumerate(forms, 1):
            self.assertEqual(saved[str(i)], editor.normalize_slot(form)[0])
        slots["4"]["icon"] = "invalid"
        with self.assertRaisesRegex(ValueError, "Orb 4: invalid_widget_icon"):
            editor.save_layout(options, key, "Mixed", slots)

    def test_calendar_slot(self):
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        slots["1"] = {"kind": "calendar", "entity_id": "calendar.home", "color": "teal", "label": "PRIVATE"}
        options, key = editor.save_layout({}, "default", "Calendar", slots)
        self.assertEqual(options["scenes"][key]["slots"]["1"], slots["1"])
        slots["1"]["entity_id"] = "sensor.test"
        with self.assertRaisesRegex(ValueError, "invalid_calendar_entity"):
            editor.save_layout(options, key, "Calendar", slots)

    def test_date_without_entity(self):
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        slots["1"] = {"kind": "date", "date_language": "de", "color": "teal"}
        options, key = editor.save_layout({}, "default", "Date", slots)
        self.assertEqual(options["scenes"][key]["slots"]["1"], slots["1"])

    def test_create_and_preserve_rotation(self):
        old = {"slots": {}, "rotation": [{"scene_id": "default", "duration": 30}]}
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        new, scene_id = editor.save_layout(old, None, "Office", slots)
        self.assertEqual(new["scenes"][scene_id]["name"], "Office")
        self.assertEqual(new["rotation"], old["rotation"])
        self.assertNotIn("scenes", old)
        self.assertNotEqual(editor.options_revision(old), editor.options_revision(new))

    def test_invalid_slots_and_duplicate_name(self):
        with self.assertRaises(ValueError):
            editor.save_layout({}, None, "Office", {})
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        with self.assertRaises(ValueError):
            editor.save_layout({}, None, "Default", slots)

    def test_valid_edit_and_invalid_rule(self):
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        slots["1"] = {"kind": "sensor", "entity_id": "sensor.test", "color": "teal",
                      "graph_minutes": 60, "graph_auto_scale": True, "decimals": 2,
                      "threshold_rules": [{"threshold": 10, "color": "red"}]}
        options, key = editor.save_layout({}, "default", "Office", slots)
        self.assertEqual(options["scenes"][key]["slots"]["1"]["decimals"], 2)
        slots["1"]["threshold_rules"] = ["invalid"]
        with self.assertRaises(ValueError):
            editor.save_layout(options, key, "Office", slots)

    def test_editor_rejects_partial_entity_id(self):
        slots = {str(i): {"kind": "disabled"} for i in range(1, 6)}
        slots["1"] = {"kind": "sensor", "entity_id": "a", "color": "teal",
                      "graph_minutes": 60, "graph_auto_scale": True}
        with self.assertRaisesRegex(ValueError, "invalid entity ID"):
            editor.save_layout({}, "default", "Office", slots)
        slots["1"]["entity_id"] = "sensor.valid"
        options, key = editor.save_layout({}, "default", "Office", slots)
        self.assertEqual(options["scenes"][key]["slots"]["1"]["entity_id"], "sensor.valid")

    def test_delete_shared_scene_without_mutating_snapshot(self):
        scenes = {"default": {"name": "Default", "slots": {}},
                  "office": {"name": "Office", "slots": {}}}
        result = editor.delete_layout(scenes, "office")
        self.assertEqual(list(result), ["default"])
        self.assertIn("office", scenes)
        result["default"]["name"] = "Changed"
        self.assertEqual(scenes["default"]["name"], "Default")
        self.assertNotEqual(editor.options_revision(scenes), editor.options_revision(result))

    def test_delete_rejects_last_or_unknown_scene(self):
        scenes = {"default": {"name": "Default", "slots": {}}}
        with self.assertRaisesRegex(ValueError, "last_scene"):
            editor.delete_layout(scenes, "default")
        with self.assertRaisesRegex(ValueError, "unknown_scene"):
            editor.delete_layout(scenes, "missing")


    def test_rotation_options_preserve_other_device_settings(self):
        old = {"rotation": [{"scene_id": "default", "duration": 30}],
               "slots": {"1": {"kind": "sensor"}}, "unrelated": "keep"}
        scenes = {"default": {"name": "Default", "slots": {}}}
        steps = [{"scene_id": "__clock__", "duration": 120},
                 {"scene_id": "default", "duration": 20},
                 {"scene_id": "default", "duration": 15}]
        result = editor.save_rotation_options(old, scenes, steps,
                                              editor.rotation_revision(old))
        self.assertEqual(result["rotation"], steps)
        self.assertTrue(result["catalog_rotation"])
        self.assertEqual(result["slots"], old["slots"])
        self.assertEqual(result["unrelated"], "keep")
        self.assertNotEqual(editor.rotation_revision(old), editor.rotation_revision(result))
        self.assertNotIn("catalog_rotation", old)

    def test_rotation_rejects_stale_revision_and_invalid_steps(self):
        old = {"rotation": []}
        scenes = {"default": {"name": "Default", "slots": {}}}
        revision = editor.rotation_revision(old)
        with self.assertRaisesRegex(ValueError, "rotation_conflict"):
            editor.save_rotation_options(old, scenes, [], "stale")
        with self.assertRaisesRegex(ValueError, "invalid_rotation_scene"):
            editor.save_rotation_options(old, scenes, [{"scene_id": "missing", "duration": 30}], revision)
        with self.assertRaisesRegex(ValueError, "invalid_rotation_duration"):
            editor.save_rotation_options(old, scenes, [{"scene_id": "default", "duration": 4}], revision)
        self.assertEqual(editor.save_rotation_options(old, scenes, [], revision)["rotation"], [])

    def test_scene_file_roundtrip_and_collision(self):
        from orbdeck_editor_test.options import slot_form_values
        forms = [
            {"kind": "weather", "entity_id": "weather.home", "weather_period": "tomorrow"},
            {"kind": "date", "date_language": "de"},
            {"kind": "calendar", "entity_id": "calendar.home", "label": "PRIVATE"},
            {"kind": "sensor", "entity_id": "sensor.print", "icon": "printer", "unit": "%"},
            {"kind": "large", "entity_id": "sensor.power", "unit": "W"},
        ]
        slots = {str(i): slot_form_values(editor.normalize_slot(form)[0])
                 for i, form in enumerate(forms, 1)}
        scenes = {"existing": {"name": "Office", "slots": {}}}
        before = deepcopy(scenes)
        raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                          "scene": {"name": "office", "slots": slots}})
        draft = editor.import_scene_draft(scenes, raw)
        self.assertIsNone(draft["id"])
        self.assertEqual(draft["name"], "office (2)")
        self.assertEqual(draft["slots"], slots)
        self.assertEqual(scenes, before)
        options, key = editor.save_layout({"scenes": scenes}, None, draft["name"], draft["slots"])
        self.assertNotEqual(key, "existing")
        self.assertEqual(options["scenes"]["existing"], before["existing"])
        self.assertEqual(len(options["scenes"]), 2)

    def test_mdi_scene_file_v4_roundtrip(self):
        from orbdeck_editor_test.options import slot_form_values
        slots = {str(i): slot_form_values({}) for i in range(1, 6)}
        slots["1"] = slot_form_values({"kind": "sensor", "entity_id": "sensor.test", "icon": "mdi:printer-3d"})
        doc = {"format": "orbdeck.scene", "version": 4, "scene": {"name": "MDI", "slots": slots}}
        draft = editor.import_scene_draft({}, json.dumps(doc))
        self.assertEqual(draft["slots"]["1"]["icon"], "mdi:printer-3d")
        for version in (1, 2, 3):
            with self.assertRaisesRegex(ValueError, "MDI icons require"):
                editor.import_scene_draft({}, json.dumps({**doc, "version": version}))
        bad = deepcopy(doc)
        bad["scene"]["slots"]["1"]["icon"] = "mdi:unknown-orbdeck"
        with self.assertRaises(ValueError):
            editor.import_scene_draft({}, json.dumps(bad))
        bad["scene"]["slots"]["1"]["icon"] = "mdi:thermometer"
        bad["scene"]["slots"]["1"]["samples"] = [0]*72
        with self.assertRaises(ValueError):
            editor.import_scene_draft({}, json.dumps(bad))

    def test_scene_file_rejects_malformed_and_full(self):
        from orbdeck_editor_test.options import slot_form_values
        slots = {str(i): slot_form_values({}) for i in range(1, 6)}
        payload = {"format": "orbdeck.scene", "version": 1,
                   "scene": {"name": "Import", "slots": slots}}
        for raw in ("{", "[]", " " * 65537, '{"version":1,"version":2}'):
            with self.assertRaises(ValueError):
                editor.import_scene_draft({}, raw)
        for version in (5, True, 1.0):
            with self.assertRaises(ValueError):
                editor.import_scene_draft({}, json.dumps({**payload, "version": version}))
        bad = deepcopy(payload)
        bad["scene"]["slots"]["1"]["kind"] = "unknown"
        with self.assertRaises(ValueError):
            editor.import_scene_draft({}, json.dumps(bad))
        bad = deepcopy(payload)
        del bad["scene"]["slots"]["5"]
        with self.assertRaises(ValueError):
            editor.import_scene_draft({}, json.dumps(bad))
        bad = deepcopy(payload)
        bad["scene"]["slots"]["1"]["extra"] = "unexpected"
        with self.assertRaises(ValueError):
            editor.import_scene_draft({}, json.dumps(bad))
        scenes = {str(i): {"name": str(i), "slots": {}} for i in range(100)}
        with self.assertRaisesRegex(ValueError, "library is full"):
            editor.import_scene_draft(scenes, json.dumps(payload))

    def test_portable_scene_rejects_malformed_unicode(self):
        from orbdeck_editor_test.options import slot_form_values
        slots = {str(i): slot_form_values({}) for i in range(1, 6)}
        payload = {"format": "orbdeck.scene", "version": 1,
                   "scene": {"name": "Grüße ☀", "slots": slots}}
        self.assertEqual(editor.import_scene_draft({}, json.dumps(payload))["name"], "Grüße ☀")
        for field in ("name", "unit"):
            doc = deepcopy(payload)
            if field == "name":
                doc["scene"]["name"] = chr(0xd800)
            else:
                doc["scene"]["slots"]["1"][field] = chr(0xdfff)
            with self.assertRaisesRegex(ValueError, "Invalid scene JSON"):
                editor.import_scene_draft({}, json.dumps(doc))

    def test_formatted_text_scene_v3_roundtrip_and_legacy_defaults(self):
        from orbdeck_editor_test.options import slot_form_values
        from orbdeck_editor_test.text_format import text_layout_progress, marquee_progress
        for form in ({"kind": "text", "label": "HELLO", "text_alignment": "right",
                      "text_size": "small", "text_max_lines": "2"},
                     {"kind": "span_text", "label": "OK", "text_alignment": "left",
                      "marquee_mode": "always", "marquee_speed": "slow"}):
            cfg, error = editor.normalize_slot(form)
            self.assertIsNone(error)
            slots = {str(i): slot_form_values(cfg) for i in range(1, 6)}
            options, key = editor.save_layout({}, None, "Formatted", slots)
            self.assertEqual(options["scenes"][key]["slots"]["1"], cfg)
            payload = {"format": "orbdeck.scene", "version": 3,
                       "scene": {"name": "Formatted", "slots": slots}}
            self.assertEqual(editor.import_scene_draft({}, json.dumps(payload))["slots"], slots)
            for version in (1, 2):
                with self.assertRaises(ValueError):
                    editor.import_scene_draft({}, json.dumps({**payload, "version": version}))
            bad = deepcopy(payload)
            del bad["scene"]["slots"]["1"]["text_alignment"]
            with self.assertRaises(ValueError):
                editor.import_scene_draft({}, json.dumps(bad))
            if form["kind"] == "text":
                self.assertEqual(text_layout_progress(cfg), 33)
            else:
                self.assertEqual(marquee_progress(cfg), 0)
                slots["2"]["marquee_speed"] = "fast"
                with self.assertRaisesRegex(ValueError, "same settings"):
                    editor.save_layout(options, key, "Formatted", slots)
        legacy, error = editor.normalize_slot({"kind": "text", "label": "HELLO",
                                                "text_alignment": "center", "text_size": "auto",
                                                "text_max_lines": "4"})
        self.assertIsNone(error)
        self.assertNotIn("text_alignment", slot_form_values(legacy))
        self.assertEqual(text_layout_progress(legacy), -1)
        for key, value in (("text_alignment", []), ("text_alignment", "justify"),
                           ("text_size", "huge"), ("text_max_lines", 2),
                           ("text_max_lines", "0")):
            self.assertEqual(editor.normalize_slot({"kind": "text", "label": "OK", key: value})[1],
                             "invalid_text_format")
        for key, value in (("marquee_mode", "unknown"), ("marquee_speed", 999)):
            self.assertEqual(editor.normalize_slot({"kind": "span_text", "label": "OK", key: value})[1],
                             "invalid_text_format")

    def test_spanning_progress_requires_identical_slots(self):
        from orbdeck_editor_test.options import slot_form_values
        cfg, error = editor.normalize_slot({"kind": "span_progress", "entity_id": "sensor.print",
                                            "minimum": 0, "maximum": 100})
        self.assertIsNone(error)
        slots = {str(i): slot_form_values(cfg) for i in range(1, 6)}
        options, key = editor.save_layout({}, None, "Print", slots)
        self.assertEqual(len(options["scenes"][key]["slots"]), 5)
        raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                          "scene": {"name": "Print", "slots": slots}})
        self.assertEqual(editor.import_scene_draft({}, raw)["slots"], slots)
        slots["2"]["maximum"] = 200
        with self.assertRaisesRegex(ValueError, "same settings"):
            editor.save_layout(options, key, "Print", slots)
        self.assertIsNotNone(editor.normalize_slot({"kind": "span_progress", "entity_id": "sensor.print",
                                                    "minimum": 100, "maximum": 0})[1])

    def test_multi_orb_text_value_roundtrip(self):
        from orbdeck_editor_test.options import slot_form_values
        from orbdeck_editor_test.formatting import multi_orb_chars
        for form in ({"kind": "span_text", "label": "READY", "color": "teal"},
                     {"kind": "span_text", "entity_id": "input_text.message"},
                     {"kind": "span_value", "entity_id": "sensor.count", "decimals": 0}):
            cfg, error = editor.normalize_slot(form)
            self.assertIsNone(error)
            slots = {str(i): slot_form_values(cfg) for i in range(1, 6)}
            options, key = editor.save_layout({}, None, "Multi", slots)
            raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                              "scene": {"name": "Multi", "slots": slots}})
            self.assertEqual(editor.import_scene_draft({}, raw)["slots"], slots)
            slots["2"]["kind"] = "disabled"
            with self.assertRaisesRegex(ValueError, "same settings"):
                editor.save_layout(options, key, "Multi", slots)
        self.assertIsNotNone(editor.normalize_slot({"kind": "span_text", "label": ""})[1])
        self.assertIsNotNone(editor.normalize_slot({"kind": "span_text", "label": "A" * 33})[1])
        self.assertIsNotNone(editor.normalize_slot({"kind": "span_value"})[1])
        self.assertEqual(multi_orb_chars("OK"), " OK  ")
        self.assertEqual(multi_orb_chars("READY NOW"), "READY")
        self.assertEqual(multi_orb_chars("ÄÖÜ"), " ÄÖÜ ")
        self.assertEqual(multi_orb_chars("123.45", numeric=True, decimals=2), "123.5")
        self.assertEqual(multi_orb_chars("-42", numeric=True), "  -42")
        self.assertEqual(multi_orb_chars("123456", numeric=True), " OVFL")
        self.assertIsNone(multi_orb_chars("unavailable", numeric=True))

    def test_long_static_multi_orb_text_roundtrip(self):
        from orbdeck_editor_test.options import slot_form_values
        cfg, error = editor.normalize_slot({"kind": "span_text", "label": "Druck fertig"})
        self.assertIsNone(error)
        self.assertEqual(cfg["label"], "DRUCK FERTIG")
        slots = {str(i): slot_form_values(cfg) for i in range(1, 6)}
        raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                          "scene": {"name": "Long text", "slots": slots}})
        self.assertEqual(editor.import_scene_draft({}, raw)["slots"], slots)

    def test_multi_orb_graph_roundtrip_and_segments(self):
        from orbdeck_editor_test.options import slot_form_values
        from orbdeck_editor_test.formatting import split_span_graph
        cfg, error = editor.normalize_slot({"kind": "span_graph", "entity_id": "sensor.power",
                                            "label": "POWER", "unit": "W", "minimum": 0,
                                            "maximum": 1000, "graph_auto_scale": False})
        self.assertIsNone(error)
        self.assertEqual(cfg["unit"], "W")
        slots = {str(i): slot_form_values(cfg) for i in range(1, 6)}
        raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                          "scene": {"name": "Power", "slots": slots}})
        self.assertEqual(editor.import_scene_draft({}, raw)["slots"], slots)
        slots["2"]["minimum"] = 10
        with self.assertRaisesRegex(ValueError, "same settings"):
            editor.save_layout({}, None, "Power", slots)
        self.assertIsNotNone(editor.normalize_slot({"kind": "span_graph", "entity_id": "sensor.power",
                                                    "minimum": 100, "maximum": 0, "graph_auto_scale": False})[1])
        self.assertEqual(split_span_graph([]), [])
        segments = split_span_graph([0, 100])
        self.assertEqual([len(s) for s in segments], [7] * 5)
        self.assertEqual([s[0] for s in segments], [0,20,40,60,80])
        self.assertEqual([s[-1] for s in segments], [20,40,60,80,100])
        self.assertEqual(split_span_graph([50,50]), [[50]*7]*5)

    def test_single_orb_text_roundtrip(self):
        from orbdeck_editor_test.options import slot_form_values
        from orbdeck_editor_test.formatting import single_orb_text
        cfg, error = editor.normalize_slot({"kind": "text", "label": "Druck fertig", "color": "#123456"})
        self.assertIsNone(error)
        self.assertEqual(cfg, {"kind": "text", "entity_id": "", "label": "DRUCK FERTIG", "color": "#123456"})
        dyn, error = editor.normalize_slot({"kind": "text", "entity_id": "sensor.status", "label": "ignored"})
        self.assertIsNone(error)
        self.assertEqual(dyn["label"], "")
        slots = {str(i): slot_form_values({}) for i in range(1,6)}
        slots["2"] = slot_form_values(cfg)
        slots["4"] = slot_form_values(dyn)
        raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                          "scene": {"name": "Text", "slots": slots}})
        self.assertEqual(editor.import_scene_draft({}, raw)["slots"], slots)
        self.assertIsNotNone(editor.normalize_slot({"kind": "text", "label": ""})[1])
        self.assertIsNotNone(editor.normalize_slot({"kind": "text", "label": "x"*33})[1])
        self.assertEqual(single_orb_text("  Druck\n  fertig "), "DRUCK FERTIG")
        self.assertEqual(single_orb_text("X"*80), "X"*31+"…")
        self.assertEqual(single_orb_text("ÄÖÜ ß µ ² ³ ₂"), "ÄÖÜ ß µ ² ³ ₂")

    def test_analog_scene_and_legacy_import(self):
        from orbdeck_editor_test.options import slot_form_values
        cfg, error = editor.normalize_slot({"kind": "analog", "clock_timezone": "Asia/Kathmandu",
                                           "clock_seconds": False, "label": "Nepal", "color": "#123456"})
        self.assertIsNone(error)
        self.assertEqual(cfg, {"kind": "analog", "clock_timezone": "Asia/Kathmandu",
                               "clock_seconds": False, "label": "NEPAL", "color": "#123456"})
        slots = {str(i): slot_form_values({}) for i in range(1, 6)}
        slots["2"] = slot_form_values(cfg)
        slots["4"] = slot_form_values({"kind": "analog", "clock_timezone": "local"})
        raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                          "scene": {"name": "Clocks", "slots": slots}})
        self.assertEqual(editor.import_scene_draft({}, raw)["slots"], slots)
        old = {str(i): slot_form_values({}) for i in range(1, 6)}
        expected = json.loads(json.dumps(old))
        for slot in old.values():
            # Reconstruct the complete pre-beta-12 exported schema, not a
            # mixture of old clock fields and new beta-13 calendar fields.
            for field in ("clock_timezone", "clock_seconds", "date_view",
                          "calendar_view", "calendar_period"):
                slot.pop(field)
        raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                          "scene": {"name": "Old", "slots": old}})
        self.assertEqual(editor.import_scene_draft({}, raw)["slots"], expected)
        for settings in ({"clock_timezone": "No/Such_Zone"}, {"clock_seconds": 1},
                         {"label": "X"*11}):
            self.assertIsNotNone(editor.normalize_slot({"kind": "analog", **settings})[1])

    def test_analog_timezone_payload(self):
        from datetime import datetime, timezone
        from orbdeck_editor_test.analog_widget import clock_payload
        instant = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)
        self.assertEqual(clock_payload({"clock_timezone": "local"}, "Europe/Berlin", instant)["value"], "3600")
        self.assertEqual(clock_payload({"clock_timezone": "Asia/Kathmandu"}, "UTC", instant)["value"], "20700")
        self.assertEqual(clock_payload({"clock_timezone": "America/New_York"}, "UTC", instant)["value"], "-18000")
        before = datetime(2026, 3, 29, 0, 59, tzinfo=timezone.utc)
        after = datetime(2026, 3, 29, 1, 0, tzinfo=timezone.utc)
        cfg = {"clock_timezone": "Europe/Berlin", "clock_seconds": False}
        self.assertEqual(clock_payload(cfg, "UTC", before)["value"], "3600")
        self.assertEqual(clock_payload(cfg, "UTC", after)["value"], "7200")
        self.assertEqual(clock_payload(cfg, "UTC", after)["progress"], 0)

    def test_calendar_view_settings_roundtrip(self):
        from orbdeck_editor_test.options import slot_form_values
        slots = {str(i): slot_form_values({}) for i in range(1, 6)}
        for i, view in enumerate(("next", "countdown", "agenda", "count"), 1):
            cfg, error = editor.normalize_slot({"kind": "calendar", "entity_id": "calendar.home",
                                                "calendar_view": view, "calendar_period": "week"})
            self.assertIsNone(error)
            slots[str(i)] = slot_form_values(cfg)
        cfg, error = editor.normalize_slot({"kind": "date", "date_view": "month", "date_language": "de"})
        self.assertIsNone(error)
        slots["5"] = slot_form_values(cfg)
        raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                          "scene": {"name": "Calendar views", "slots": slots}})
        self.assertEqual(editor.import_scene_draft({}, raw)["slots"], slots)
        old = {str(i): slot_form_values({}) for i in range(1,6)}
        expected = deepcopy(old)
        for slot in old.values():
            for field in ("calendar_view", "calendar_period", "date_view"):
                slot.pop(field)
        raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                          "scene": {"name": "Old", "slots": old}})
        self.assertEqual(editor.import_scene_draft({}, raw)["slots"], expected)
        # A real beta-12 export can already contain an analog clock.
        old["2"] = slot_form_values({"kind": "analog", "clock_timezone": "Asia/Kathmandu",
                                     "clock_seconds": False, "label": "NEPAL"})
        expected["2"] = deepcopy(old["2"])
        for field in ("calendar_view", "calendar_period", "date_view"):
            old["2"].pop(field)
        raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                          "scene": {"name": "Beta 12", "slots": old}})
        self.assertEqual(editor.import_scene_draft({}, raw)["slots"], expected)
        # Reject the impossible hybrid schema that the old test generated.
        hybrid = deepcopy(expected)
        for slot in hybrid.values():
            slot.pop("clock_timezone")
            slot.pop("clock_seconds")
        raw = json.dumps({"format": "orbdeck.scene", "version": 1,
                          "scene": {"name": "Hybrid", "slots": hybrid}})
        with self.assertRaisesRegex(ValueError, "invalid scene file fields"):
            editor.import_scene_draft({}, raw)
        self.assertIsNotNone(editor.normalize_slot({"kind": "date", "date_view": "bad"})[1])
        self.assertIsNotNone(editor.normalize_slot({"kind": "calendar", "entity_id": "calendar.home",
                                                     "calendar_view": "bad"})[1])
