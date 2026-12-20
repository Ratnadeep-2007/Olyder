import csv
from io import StringIO
import unittest

from invoice_csv import export_invoices


class InvoiceCsvTests(unittest.TestCase):
    def setUp(self):
        invoices = [("INV-101", 12500), ("INV-102", 20000)]
        self.reader = csv.DictReader(StringIO(export_invoices(invoices)))

    def test_headers(self):
        self.assertEqual(self.reader.fieldnames, ["invoice_id", "amount_paise"])

    def test_rows(self):
        self.assertEqual([row["invoice_id"] for row in self.reader], ["INV-101", "INV-102"])

    def test_total(self):
        amounts = [int(row["amount_paise"]) for row in self.reader]
        self.assertEqual(sum(amounts), 32500)
        self.assertEqual(amounts, [12500, 20000])
