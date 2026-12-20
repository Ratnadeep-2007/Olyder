"""SecondLook demo: export invoice IDs and integer amounts in paise."""

import csv
from collections.abc import Sequence
from io import StringIO


def export_invoices(invoices: Sequence[tuple[str, int]]) -> str:
    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(("invoice_id", "amount_paise"))
    writer.writerows(invoices)
    return output.getvalue()
