# Product Cleaner API

A small Django REST Framework service that imports a supplier CSV, cleans and validates product rows, resolves duplicate SKUs, and exposes list/detail/create endpoints.

## Requirements

- Python 3.12+
- Django 5.1+
- Django REST framework
- SQLite (included with Python)
- Data Processing: Python CSV module
- Testing: Django Test Framework, DRF APIClient

## Project Overview

Supplier CSV files can contain inconsistent formatting, invalid values, missing fields, and duplicate product records.

This project addresses those issues through a reusable data-cleaning pipeline and a custom Django management command.

The application performs the following operations:

1. Reads product records from a CSV file.

2. Normalizes and validates each field.

3. Rejects invalid records and records the corresponding rejection reason.

4. Resolves duplicate SKUs by retaining the record with the latest updated_at date. If dates are equal, the later row in the CSV is retained.

5. Saves the valid, deduplicated records to SQLite.

6. Exposes REST APIs to access and create products.



## Setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python manage.py migrate
```

## Import the supplied data

Place `products.csv` in the project root, then run:

```bash
python manage.py clean_products products.csv
```

The command replaces the product table transactionally with the latest valid row per cleaned SKU. It writes `rejects.csv` next to the input file and prints one JSON summary line. Re-running the same input is idempotent.

## Run the API

```bash
python manage.py runserver
```

Endpoints:

- `GET /api/products/` — 5 per page, ordered by SKU
- `GET /api/products/?category=lighting` — category filter
- `GET /api/products/?page=2` — pagination
- `GET /api/products/LMP-001/` — detail
- `POST /api/products/` — create a product (JSON)

Example create request:

```json
{
  "sku": "LMP-010",
  "name": "Reading lamp",
  "category": "lighting",
  "price_paise": 450000,
  "stock": 3
}
```

`updated_at` on create and defaults to today's date.

## Tests

```bash
python manage.py test
```

## Implementation notes

- Validation and normalization live in `products/cleaning.py`, separate from the management command and API.
- CSV validation follows the required field order and records the first failure only.
- For duplicate SKUs, the latest date wins; on equal dates, the later input row wins.
- `price` is parsed with `Decimal` to avoid floating-point rounding.
- The import is wrapped in a database transaction.
- `rejects.csv` contains the original CSV line number, including the header as line 1.

## Time spent

Actual time spent: **2 Hours and 25 Minutes**.

## AI tools

I primarily worked through the project implementation myself, using Python and Django to understand the requirements and organize the application into separate components.

I used ChatGPT as a supplementary development assistant during the process.

Areas where I used it:

Discussing the Django project structure and responsibilities of individual components.

Clarifying CSV validation and duplicate-resolution edge cases.

Troubleshooting environment setup, migrations, and API behavior.

Reviewing test expectations and improving error handling.

One change I made: I adjusted the expected CSV rejection counts after checking the supplied data and explicitly configured SKU whitespace trimming in the API serializer so normalization happens before format validation. I also verified the Git commit sequence against the actual work rather than creating artificial historical commits.

I reviewed the suggestions against the assignment requirements and made changes where needed. The final implementation and its behavior should be verified through the included tests.


