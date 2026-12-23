import asyncio
import json
import unittest
from dataclasses import replace

from hidden_moves import Moves
from hidden_moves.adapters import CapabilityCatalog

from machine_techniques import (
    CatalogIdentity,
    CommandError,
    Entity,
    ReferenceContext,
    ReferenceSlot,
    Technique,
    TechniqueCatalog,
)
from machine_techniques.techniques import builtin_catalog


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.calls = []

        def inspect_project(target: str) -> str:
            self.calls.append(target)
            return target

        self.moves = Moves()
        self.moves.learn(inspect_project)
        self.technique = Technique(
            "project.inspect", "inspect_project", "Inspect a project.", "Inspect {target}.",
            reference_slots=(ReferenceSlot("target", "project"),), version="1",
        )
        self.context = ReferenceContext(
            (Entity("p1", "project", "Sample", "workspace/sample"),), focus=("p1",)
        )

    def catalog(self, *, catalog_version="1", capability_version="1", technique=None):
        return TechniqueCatalog(
            CapabilityCatalog(self.moves, ["inspect_project"]),
            [technique or self.technique],
            identity=CatalogIdentity("example.projects", catalog_version),
            capability_versions={"inspect_project": capability_version},
        )

    def record(self):
        catalog = self.catalog()
        return catalog.export_plan(
            catalog.compile("Inspect it.", context=self.context), context=self.context
        )

    def test_json_round_trip_and_explicit_authorization(self):
        saved = json.loads(json.dumps(self.record()))
        destination = self.catalog()
        preview = destination.restore_plan(saved, context=self.context)
        self.assertEqual(preview.to_dict(), saved["preview"])
        self.assertEqual(self.calls, [])
        with self.assertRaises(CommandError) as rejected:
            asyncio.run(destination.execute(preview, authorize=lambda _: False, context=self.context))
        self.assertEqual(rejected.exception.code, "denied")
        self.assertEqual(self.calls, [])
        self.assertEqual(
            asyncio.run(destination.execute(preview, authorize=lambda _: True, context=self.context)),
            "workspace/sample",
        )
        self.assertEqual(self.calls, ["workspace/sample"])

    def test_all_revisions_and_schema_drift_are_checked(self):
        saved = self.record()
        for destination in (
            self.catalog(catalog_version="2"),
            self.catalog(capability_version="2"),
            self.catalog(technique=replace(self.technique, version="2")),
            self.catalog(technique=replace(self.technique, forms=("Check {target}.",))),
        ):
            with self.subTest(contract=destination.contract("project.inspect")):
                with self.assertRaises(CommandError) as rejected:
                    destination.restore_plan(saved, context=self.context)
                self.assertEqual(rejected.exception.code, "stale_contract")
        saved["contract"]["capability"]["output_schema"]["type"] = "integer"
        with self.assertRaises(CommandError) as rejected:
            self.catalog().restore_plan(saved, context=self.context)
        self.assertEqual(rejected.exception.code, "stale_contract")
        self.assertEqual(self.calls, [])

    def test_current_context_and_typed_preview_must_match(self):
        changed = ReferenceContext(
            (Entity("p2", "project", "Sample", "workspace/sample"),), focus=("p2",)
        )
        for context in (None, changed):
            with self.subTest(context=context), self.assertRaises(CommandError) as rejected:
                self.catalog().restore_plan(self.record(), context=context)
            self.assertEqual(rejected.exception.code, "stale_preview")
        catalog = builtin_catalog()
        saved = catalog.export_plan(catalog.compile('Find 1 in "1 2 3".'))
        saved["preview"]["arguments"]["value"] = True
        with self.assertRaises(CommandError) as rejected:
            catalog.restore_plan(saved)
        self.assertEqual(rejected.exception.code, "stale_preview")
        self.assertEqual(self.calls, [])

    def test_unversioned_catalog_and_invalid_records(self):
        capabilities = CapabilityCatalog(self.moves, ["inspect_project"])
        technique = replace(self.technique, version=None)
        local = TechniqueCatalog(capabilities, [technique])
        preview = local.compile("Inspect it.", context=self.context)
        with self.assertRaises(CommandError) as rejected:
            local.export_plan(preview, context=self.context)
        self.assertEqual(rejected.exception.code, "contract")
        with self.assertRaises(ValueError):
            TechniqueCatalog(capabilities, [technique], identity=CatalogIdentity("example", "1"))
        for record in ({}, {**self.record(), "format": True}, {**self.record(), "preview": []}):
            with self.subTest(record=record), self.assertRaises(CommandError) as rejected:
                self.catalog().restore_plan(record, context=self.context)
            self.assertEqual(rejected.exception.code, "portable_plan")
