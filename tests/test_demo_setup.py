import csv
import tempfile
import unittest

from pathlib import Path

from src.tracepilot.demo_setup import (
    create_demo_data,
)


class TestDemoSetup(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.raw = Path(self.temp.name) / "raw"

    def test_creates_both_sample_files(self):
        result = create_demo_data(self.raw)

        self.assertEqual(
            len(result["created"]),
            2,
        )

        with (
            self.raw / "orders_healthy.csv"
        ).open(newline="") as file:
            columns = csv.DictReader(file).fieldnames

        self.assertEqual(
            columns,
            ["order_id", "customer_id", "amount"],
        )

        with (
            self.raw / "orders_broken.csv"
        ).open(newline="") as file:
            columns = csv.DictReader(file).fieldnames

        self.assertEqual(
            columns,
            ["order_id", "customer_key", "amount"],
        )

    def test_never_overwrites_existing_csv(self):
        self.raw.mkdir()

        source = self.raw / "orders_broken.csv"
        original = b"IMPORTANT,EXISTING,DATA\n"

        source.write_bytes(original)

        result = create_demo_data(self.raw)

        self.assertEqual(
            source.read_bytes(),
            original,
        )

        self.assertIn(
            "orders_broken.csv",
            result["preserved"],
        )

    def test_second_run_is_safe(self):
        create_demo_data(self.raw)

        result = create_demo_data(self.raw)

        self.assertEqual(result["created"], [])
        self.assertEqual(
            len(result["preserved"]),
            2,
        )

    def test_rejects_symlink_directory(self):
        target = Path(self.temp.name) / "target"
        target.mkdir()

        self.raw.symlink_to(
            target,
            target_is_directory=True,
        )

        with self.assertRaises(ValueError):
            create_demo_data(self.raw)


if __name__ == "__main__":
    unittest.main()
