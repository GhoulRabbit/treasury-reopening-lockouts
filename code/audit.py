"""Separate rational reconstruction and sharp endpoint bounds.
Only the four input files enter the reconstruction. Calculations use integers
in units of 1e-9 dollars per $100. Compare against rebuild.py at the end.
"""
from pathlib import Path
from datetime import date, timedelta
from fractions import Fraction as R
from itertools import product, accumulate
from math import prod
from decimal import Decimal as D
import csv
from rebuild import put
root = Path(__file__).resolve().parents[1]
n = 10**9
day = timedelta(1)
parse = date.fromisoformat
def rows(f,d='data'):
    with (root/d/(f+'.csv')).open(encoding='utf-8',newline='') as x:
        return list(csv.DictReader(x))
def exact(x):
    y=R(x)
    assert y.denominator==1
    return y.numerator
def units(x):return exact(R(x)*n)
def dec(x):return D(x)/n
def usd(x):return dec(x)/100
def nearest(z):
    assert z>=0
    return (2*z.numerator+z.denominator)//(2*z.denominator)
def main():
    sales=rows('sales')
    bills=rows('bills')
    daily=rows('daily')
    faces=rows('faces')
    acct={(r['original_dated_date'],parse(r['start_of_accrual_period'])):
          units(r['daily_accrued_int']) for r in daily}
    def sel(r):return parse(r['issue_date'])
    def base(r):return parse(r['frn_index_determination_date'])
    auction={}
    for r in bills:
        t=parse(r['auction_date'])
        k=(parse(r['maturity_date'])-sel(r)).days
        h=R(r['high_discnt_rate'])
        auction[t]=nearest(36000*n*h/(36000-k*h))
    def latest(t):return max(v for v in auction if v<t)
    def amount(v):return nearest(R(max(0,auction[v]+spread),360))
    bounds=[]; records=[]
    for key in sorted(set(s['dated_date'] for s in sales)):
        cohort=sorted([s for s in sales if s['dated_date']==key],key=sel)
        orig=cohort[0]
        spread=units(orig['spread'])
        month=cohort[-1]['issue_date'][:7]
        tab=[f for f in faces if f['dated_date']==key and f['record_date'].startswith(month)]
        q=[exact(R(next(f['issued_amt'] for f in tab if sel(f)==sel(s)))*10**6) for s in cohort]
        assert len(tab)==len(q)
        # Across the available rows, total non-null outstanding must tie.
        assert sum(q)==sum(exact(10**6*R(f['outstanding_amt'])) for f in tab
                           if f['outstanding_amt']!='null'), key
        w=list(accumulate(q))
        gap=[0]
        sets=[]; ds=[]; ns=[]
        ref=0
        t=parse(key)
        for j,s in enumerate(cohort):
            # No other coupon intervenes between the original dated date and final sale.
            while t<sel(s):
                ref+=amount(base(orig) if t==parse(key) else latest(t))
                t+=day
            bill=latest(t)
            change=amount(base(s))-amount(bill)
            if not j:
                if s['accrued_int_per100']!='null':assert units(s['accrued_int_per100'])==ref
                continue
            g=units(s['accrued_int_per100'])-ref
            gap.append(g)
            length=(t-bill).days if bill!=base(s) else 0
            choices=[0] if change==0 else list(range(length+1))
            cells=[(key,bill+day*i) for i in range(1,length+1)]
            for i,cell in enumerate(cells):
                if cell in acct:
                    choices=[l for l in choices if amount(bill)+int(l>i)*change==acct[cell]]
            sets.append(choices)
            ds.append(change)
            ns.append(length)
            records.append(dict(vintage=key,settlement=t,invoice_gap=dec(g),
                         horizon=length,per_day_delta=dec(change),observed=int((key,t) in acct),
                         later=int(j<len(cohort)-1)))
        # In each active window allow any integer prefix on the older fixing.
        # Each subsequent invoice carries all past windows, and excludes its own day.
        ok=[]
        for ls in product(*sets):
            cum=0
            for l,b,k,g in zip(ls,ds,ns,gap[1:]):
                if cum+max(0,min(l,k-1))*b!=g:break
                cum+=l*b
            else:
                ok.append(ls)
        assert ok
        full=tuple(k if b else 0 for b,k in zip(ds,ns))
        assert full in ok
        v=sel(cohort[-1])
        miss=ds[-1]!=0 and (key,v) not in acct
        assert len(ok)==1+int(miss)
        assert all(x[:-1]==full[:-1] for x in ok)
        known=sum(w[i]*(gap[i+1]-gap[i]) for i in range(len(ds)))
        extra=w[-1]*ds[-1]
        assert known==w[-1]*gap[-1]-sum(f*h for f,h in zip(q,gap))
        lo=min(0,extra) if miss else extra
        hi=max(0,extra) if miss else extra
        feasible=[sum(q[i]*(sum(l*b for l,b in zip(ls,ds))-gap[i]) for i in range(len(q))) for ls in ok]
        assert (min(feasible),max(feasible))==(known+lo,known+hi)
        bounds.append(dict(vintage=key,final_settlement=v,invoice_component=usd(known),
             full_extra=usd(extra),point=usd(known+extra),low=usd(known+lo),high=usd(known+hi),
             missing_active_endpoint=int(miss),calendars=len(ok)))
    # No event output from rebuild.py enters the analysis above.
    cohorts=rows('cohorts','results')
    ev=rows('events','results')
    assert len(records)==len(ev)
    for r,b in zip(records,ev):
        assert r['settlement']==parse(b['settlement']) and r['vintage']==b['vintage']
        assert r['per_day_delta']==D(b['per_day_diff']) and r['horizon']==int(b['days'])
    for v in bounds:
        net=sum(D(r['net_dollars']) for r in cohorts if r['vintage']==v['vintage'])
        assert net==v['point']
    put('audit',records)
    put('bounds',bounds)
    def stats(g):
        return tuple(sum(r[k] for r in g) for k in ('point','low','high'))
    print('Fixed-face point, sharp interval',*stats(bounds))
    print('Joint binary completions',prod(r['calendars'] for r in bounds))
    print('Largest upper bound leaving one vintage out',max(stats(bounds)[2]-v['high'] for v in bounds))
    assert prod(r['calendars'] for r in bounds)==64
    assert stats(bounds)[2]<0
if __name__=='__main__':main()
