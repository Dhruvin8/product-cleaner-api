import csv
import json
from collections import Counter
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from products.cleaning import RowValidationError, clean_csv_row
from products.models import Product


class Command(BaseCommand):
    help = "Clean a supplier product CSV and replace the Product table with its latest valid rows."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", type=str)

    def handle(self, *args, **options):
        csv_path = Path(options["csv_path"])
        if not csv_path.is_file():
            raise CommandError(f"CSV file not found: {csv_path}")

        rejected = Counter()
        rejects = []
        # sku -> (cleaned row, source line number). Replacing on equal dates
        # ensures the lower row in the file wins ties.
        latest_by_sku = {}

        try:
            with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
                reader = csv.DictReader(source)
                required = {"sku", "name", "category", "price", "stock", "updated_at"}
                if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
                    raise CommandError("CSV is missing one or more required columns.")
                for line_number, raw_row in enumerate(reader, start=2):
                    try:
                        cleaned = clean_csv_row(raw_row)
                    except RowValidationError as exc:
                        rejected[exc.reason] += 1
                        rejects.append({"line": line_number, "reason": exc.reason})
                        continue

                    sku = cleaned["sku"]
                    previous = latest_by_sku.get(sku)
                    if previous is None or cleaned["updated_at"] >= previous[0]["updated_at"]:
                        latest_by_sku[sku] = (cleaned, line_number)
        except (OSError, UnicodeError, csv.Error) as exc:
            raise CommandError(f"Could not read CSV: {exc}") from exc

        duplicates_dropped = 0
        # Count all valid rows not retained, including multiple occurrences.
        # Each accepted row after the first for a SKU replaces/loses one row.
        # The total is valid-row count minus distinct valid SKU count.
        # Compute it independently while preserving latest-date selection.
        valid_counts = Counter()
        with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            for raw_row in reader:
                try:
                    row = clean_csv_row(raw_row)
                except RowValidationError:
                    continue
                valid_counts[row["sku"]] += 1
        duplicates_dropped = sum(count - 1 for count in valid_counts.values())

        with (csv_path.parent / "rejects.csv").open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=["line", "reason"])
            writer.writeheader()
            writer.writerows(rejects)

        products = [Product(**row_and_line[0]) for row_and_line in latest_by_sku.values()]
        with transaction.atomic():
            Product.objects.all().delete()
            Product.objects.bulk_create(products)

        summary = {
            "loaded": len(products),
            "rejected": dict(sorted(rejected.items())),
            "duplicatesDropped": duplicates_dropped,
        }
        self.stdout.write(json.dumps(summary, separators=(",", ":")))
