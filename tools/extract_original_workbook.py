#!/usr/bin/env python3
"""Extract source-preserving reference rows from the original IMPACT 2.6 XLSB workbook."""
import argparse, hashlib, json, os
from datetime import datetime, timezone
from pyxlsb import open_workbook

KEY_SHEETS = [
    "Master List", "All Country Natl Data_1", "All Country Natl Data_2",
    "Country Info_WHO", "Country match for missing data", "National Profile",
    "Coefficents by Method_Results", "LAPM Users", "LAPM_Preg Averted",
    "LAPM_Maternal Deaths", "Client Profile_Adopters", "Client Profile_Continuers",
    "Client Profile_Provider changer", "Optional Data", "Market Shares",
    "National CPR and Users", "CPR Calc_org", "Natl Reduction", "CPR Goal",
    "Add User Goal", "FP Market Share Goal", "PAC SA Goals",
]
METHOD_SHEETS = [
    "F Steril", "M Steril", "10yr IUD", "5yr IUD", "5&6yr IUS", "3yr IUS",
    "5yr Implant", "4yr Implant", "3yr Implant", "Condom_Free", "Condom_Paid",
    "Female Condom_Free", "Female Condom_Paid", "Pills", "Diaphragms",
    "Foam Tablets", "1-month injectables", "2-month injectables",
    "3-month injectables", "Vaginal Rings", "Contraceptive Patch",
    "SDM Clients", "LAM Clients", "EC", "Country specific method 1",
    "Country specific method 2",
]

def sha256(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    return h.hexdigest()

def nonempty_rows(book, sheet):
    rows=[]
    with book.get_sheet(sheet) as sh:
        for n,row in enumerate(sh.rows(),1):
            values=[cell.v for cell in row]
            if any(v is not None and v != "" for v in values):
                rows.append({"row_number":n,"values":values})
    return rows

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("workbook")
    ap.add_argument("--output",default="data/original_impact_26_reference_library.json")
    args=ap.parse_args()
    with open_workbook(args.workbook) as book:
        names=book.sheets
        inventory=[]
        for name in names:
            rows=nonempty_rows(book,name)
            inventory.append({"sheet":name,"nonempty_rows":len(rows),
                              "last_nonempty_row":max((r["row_number"] for r in rows),default=0)})
        selected=[s for s in dict.fromkeys(KEY_SHEETS+METHOD_SHEETS) if s in names]
        sheets={s:{"rows":nonempty_rows(book,s)} for s in selected}
    payload={"metadata":{
        "source_file":os.path.basename(args.workbook),
        "source_sha256":sha256(args.workbook),
        "extracted_at_utc":datetime.now(timezone.utc).isoformat(),
        "worksheet_count":len(names),
        "extraction_method":"pyxlsb cached cell values",
        "limitations":[
            "This extraction preserves stored cell values and worksheet row positions; it does not evaluate Excel formulas.",
            "Formula cells may be blank or may contain cached values that are not refreshed.",
            "Imported values are source reference data and are not automatically approved for calculations.",
            "National Profile is a selected-country profile view, not a complete country-by-country profile dataset."
        ]},
        "inventory":inventory,"sheets":sheets}
    os.makedirs(os.path.dirname(args.output) or ".",exist_ok=True)
    with open(args.output,"w",encoding="utf-8") as f:
        json.dump(payload,f,ensure_ascii=False,separators=(",",":"))
    print(f"Extracted {len(sheets)} sheets and {sum(len(x['rows']) for x in sheets.values())} populated rows to {args.output}")

if __name__=="__main__": main()
