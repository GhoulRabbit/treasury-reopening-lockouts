"""Canonical public Treasury extracts, not required to rerun the frozen panel.

  python -B code/source.py --fresh FOLDER
  python -B code/source.py --local FOLDER
The rolling daily table drops matured notes. The committed data/ files are
the inputs. A future 'fresh' download can have less coverage or revisions.
"""
import argparse, csv, hashlib, json, urllib.request as url, urllib.parse as parse
from pathlib import Path

base = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
a = "v1/accounting/od/auctions_query"
queries = {
  "frna": (a, 1000,"floating_rate:eq:Yes,auction_date:gte:2014-01-01"),
  "bills": (a, 1000,"security_term:eq:13-Week,auction_date:gte:2014-01-01"),
  "flt": ("v1/debt/mspd/mspd_table_3_market", 10000,
          "security_class1_desc:eq:Floating Rate Notes,record_date:gte:2014-01-01"),
  "fr": ("v1/accounting/od/frn_daily_indexes_v2",10000,None)}
stop = "2026-09-30"
fields = {
  "bills": "auction_date issue_date maturity_date high_discnt_rate",
  "sales": "dated_date announcemt_date auction_date issue_date maturity_date reopening first_int_payment_date spread frn_index_determination_date frn_index_determination_rate accrued_int_per100 currently_outstanding offering_amt total_accepted",
  "faces": "dated_date record_date issue_date maturity_date issued_amt redeemed_amt outstanding_amt",
  "daily": "original_dated_date original_issue_date maturity_date spread start_of_accrual_period end_of_accrual_period daily_index daily_int_accrual_rate daily_accrued_int int_pymt_period_accrued_int accr_int_per_amt"}
def link(k):
    path,size,fil=queries[k]
    z = {"page[size]":size}
    if fil:
        z["filter"]=fil
    return base+path+"?"+parse.urlencode(z,safe="[],:-")

def make(where, fresh):
    def read(k):
        f=where/(k+".json")
        if fresh:
            if f.exists():raise FileExistsError(f)
            with url.urlopen(url.Request(link(k),headers={"User-Agent":"ResearchReplication/1.0"}),timeout=60) as r:
                f.write_bytes(r.read())
        obj=json.loads(f.read_bytes())
        assert len(obj["data"])==int(obj["meta"]["total-count"]), "pagination required"
        return obj["data"]
    def emit(kind,rows,keys):
        f=where.parent/"data"/(kind+".csv")
        f.parent.mkdir(exist_ok=True)
        ff=fields[kind].split()
        with f.open("w",encoding="utf8",newline="") as h:
            z=csv.writer(h,lineterminator="\n")
            z.writerow(ff)
            for r in sorted(rows,key=lambda d:tuple(d[k] for k in keys.split())):
                z.writerow([r[k] for k in ff])
        print(kind,len(rows),hashlib.sha256(f.read_bytes()).hexdigest())
    bills=[r for r in read("bills") if r["auction_date"]<=stop and r["security_term"]=="13-Week"]
    sales=[r for r in read("frna") if r["issue_date"]<=stop and r["floating_rate"]=="Yes"]
    ids={r["cusip"]:r["dated_date"] for r in sales}
    assert len(set(ids.values()))==len(ids)
    assert all(r["dated_date"]==ids[r["cusip"]] for r in sales)
    frows=read("flt")
    faces=[]
    months={(r["cusip"],r["issue_date"][:7]) for r in sales}
    for r in frows:
        i=r["security_class2_desc"]
        if (i,r["record_date"][:7]) in months:
            assert r["security_class1_desc"]=="Floating Rate Notes"
            faces.append(dict(r,dated_date=ids[i]))
    daily=[r for r in read("fr") if r["cusip"] in ids and r["start_of_accrual_period"]<=stop]
    assert all(r["original_dated_date"]==ids[r["cusip"]] for r in daily)
    emit("bills",bills,"auction_date")
    emit("sales",sales,"issue_date")
    emit("faces",faces,"record_date issue_date")
    emit("daily",daily,"original_dated_date start_of_accrual_period")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    a1=parser.add_mutually_exclusive_group(required=True)
    a1.add_argument("--fresh",type=Path)
    a1.add_argument("--local",type=Path)
    opt=parser.parse_args()
    out=opt.fresh or opt.local
    if (out/"data").exists():raise SystemExit("Use an empty output directory.")
    (out/"raw").mkdir(parents=True,exist_ok=True)
    make(out/"raw",bool(opt.fresh))
