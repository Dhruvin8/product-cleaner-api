import csv
import json
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from .cleaning import clean_csv_row
from .models import Product

SAMPLE_CSV = """sku,name,category,price,stock,updated_at
LMP-001,Maple lamp,lighting,8000,12,2026-05-02
lmp-002,  Birch   desk lamp ,Lighting,"₹6,500",4,2026-05-03
LMP-003,Brass floor lamp,lighting,"14,999.50",2,2026-05-03
 STL-001,Cedar stool,seating,12000,7,2026-05-01
STL-002,Oak bar stool,SEATING ,9800.00,,2026-05-04
STL-003,Pine footstool,seating,free,3,2026-05-04
CHR-001,Walnut chair,seating,18500,-2,2026-05-05
CHR-002,,seating,15000,5,2026-05-05
SHF-001,Linden shelf,storage,18000,9,2026-05-06
SHF-002,Ash wall shelf,storage,7200,3.5,2026-05-06
SHF-003,Elm bookcase,storage,0,1,2026-05-07
BOX-01,Cane basket,storage,1500,20,2026-05-07
BOX-002,Cane basket,storage,1500,20,2026-05-08
BOX-003,Felt bin,decor,900,15,2026-05-08
LMP-001,Maple lamp,lighting,8200,10,2026-05-09
STL-001,Cedar stool,seating,11500,6,2026-04-28
RUG-001,Jute rug,storage,"4,200",8,2026-13-01
SHF-001,Linden shelf,storage,18500,8,2026-05-06
LMP-004,Paper lantern,lighting," 2,400 ",30,2026-05-10
STL-004,Teak stool,seating,"₹10,250.75",0,2026-05-10
CAB-001,Rattan cabinet,storage,22000,abc,2026-05-11
CAB-002,Rattan cabinet tall,storage,26000,2,2026-05-11
"""


class CleaningFunctionTests(TestCase):
    def test_messy_values(self):
        row = {
            "sku": " lmp-002 ", "name": "  Birch   desk lamp ",
            "category": " Lighting ", "price": " ₹6,500 ",
            "stock": "", "updated_at": "2026-05-03",
        }
        cleaned = clean_csv_row(row)
        self.assertEqual(cleaned["price_paise"], 650000)
        self.assertEqual(cleaned["name"], "Birch desk lamp")
        self.assertEqual(cleaned["stock"], 0)


class CleanProductsCommandTests(TestCase):
    def test_import_summary_and_idempotency(self):
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "products.csv"
            csv_path.write_text(SAMPLE_CSV, encoding="utf-8")
            first_output = []
            from io import StringIO
            out = StringIO()
            call_command("clean_products", str(csv_path), stdout=out)
            summary = json.loads(out.getvalue().strip().splitlines()[-1])

            self.assertEqual(summary, {
                "loaded": 10,
                "rejected": {
                    "invalid_sku": 1,
                    "invalid_price": 2,
                    "invalid_stock": 3,
                    "missing_name": 1,
                    "unknown_category": 1,
                    "invalid_date": 1,
                },
                "duplicatesDropped": 3,
            })
            self.assertEqual(Product.objects.count(), 10)
            self.assertEqual(Product.objects.get(sku="LMP-001").price_paise, 820000)
            self.assertEqual(Product.objects.get(sku="SHF-001").price_paise, 1850000)

            out2 = StringIO()
            call_command("clean_products", str(csv_path), stdout=out2)
            self.assertEqual(Product.objects.count(), 10)
            self.assertEqual(json.loads(out2.getvalue().strip().splitlines()[-1]), summary)

            with (Path(directory) / "rejects.csv").open(newline="") as f:
                rejects = list(csv.DictReader(f))
            self.assertEqual(len(rejects), 9)


class ProductAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_create_valid_bad_category_and_duplicate(self):
        payload = {
            "sku": "lmp-010", "name": "  Reading   lamp ",
            "category": " Lighting ", "price_paise": 450000, "stock": 3,
        }
        response = self.client.post("/api/products/", payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["sku"], "LMP-010")
        self.assertEqual(response.data["name"], "Reading lamp")

        bad = {**payload, "sku": "LMP-011", "category": "decor"}
        response = self.client.post("/api/products/", bad, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("category", response.data)

        response = self.client.post("/api/products/", payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("sku", response.data)

    def test_category_filter_and_pagination(self):
        for i in range(7):
            Product.objects.create(
                sku=f"LMP-{i:03d}", name=f"Lamp {i}", category="lighting",
                price_paise=1000, stock=1, updated_at="2026-05-01",
            )
        Product.objects.create(
            sku="STL-001", name="Stool", category="seating",
            price_paise=2000, stock=2, updated_at="2026-05-01",
        )
        response = self.client.get("/api/products/?category=lighting")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 7)
        self.assertEqual(len(response.data["results"]), 5)
        self.assertTrue(all(p["category"] == "lighting" for p in response.data["results"]))
        self.assertIsNotNone(response.data["next"])

    def test_detail_and_404(self):
        Product.objects.create(
            sku="LMP-001", name="Lamp", category="lighting",
            price_paise=820000, stock=10, updated_at="2026-05-09",
        )
        self.assertEqual(self.client.get("/api/products/LMP-001/").status_code, 200)
        self.assertEqual(self.client.get("/api/products/NOPE-001/").status_code, 404)
