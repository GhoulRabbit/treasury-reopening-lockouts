"""Rebuild FRN invoice, daily and reopening evidence from the four frozen CSVs."""
import csv, bisect
from decimal import Decimal as Q, ROUND_HALF_UP
from pathlib import Path
from collections import defaultdict, Counter
from datetime import date, timedelta

root=Path(__file__).resolve().parents[1]
data=root/'data'
out=root/'results'
day=timedelta(days=1)
stop=date(2026,9,30)
D=date.fromisoformat
n9=Q("0.000000001")
def round9(z):
    return z.quantize(n9,rounding=ROUND_HALF_UP)
def interval(a,b):
    while a<b:
        yield a
        a+=day
def read(name):
    with (data/(name+'.csv')).open('r',encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))
def num(x):return format(x,'f') if isinstance(x,Q) else x
def put(name,rows):
    with (out/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        z=csv.writer(f,lineterminator='\n')
        z.writerow(list(rows[0]))
        for r in rows:
            assert list(r)==list(rows[0])
            z.writerow([num(x) for x in r.values()])

def by(xs,col):
    grp=defaultdict(list)
    for r in xs:grp[r[col]].append(r)
    return grp
def face(d,settle,month,faces):
    r=faces[d,settle,month]
    assert Q(r["redeemed_amt"])==0
    return Q(r['issued_amt'])*10**6
def check():
    out.mkdir(exist_ok=True)
    sales=read('sales')
    bills=read('bills')
    fs=read('faces')
    ds=read('daily')
    assert (len(sales),len(bills),len(fs),len(ds))==(155,665,297,2348)
    faces={(r['dated_date'],r['issue_date'],r['record_date'][:7]):r for r in fs}
    assert len(faces)==len(fs)
    assert all(Q(r['redeemed_amt'])==0 for r in fs)
    days={(r['original_dated_date'],D(r['start_of_accrual_period'])):r for r in ds}
    assert len(days)==len(ds)
    # Rates in percentage points, not fractions. A 13-week bill need not run 91 days.
    index={}
    high={}
    tenor={}
    for r in bills:
        t=D(r['auction_date'])
        h=high[t]=Q(r['high_discnt_rate'])
        k=tenor[t]=(D(r['maturity_date'])-D(r['issue_date'])).days
        index[t]=round9(h/(1-h*k/36000))
    auctions=sorted(index)
    assert len(auctions)==len(bills) and min(auctions)==D('2014-01-06')
    def prev(t):
        j=bisect.bisect_left(auctions,t)
        assert j>0
        return auctions[j-1]
    def rate(k,s):return round9(max(Q(0),index[k]+s)/360)
    def fday(r):return D(r['frn_index_determination_date'])
    def settle(r):return D(r['issue_date'])
    dates={D(r['dated_date']):fday(r) for r in sales if r['reopening']=='No'}
    for r in sales:
        assert high[fday(r)]==Q(r['frn_index_determination_rate'])
        assert fday(r)<=prev(settle(r))
    # Construct all calendars before looking at accrued-interest or daily data.
    # Payment lockouts use the new quarterly note's designated bill fixing.
    # This is tested where daily observations are available.
    ev=[]; invoice=[]; joined=[]; first_period=[]; convention=[]
    event_sums=Counter()
    same_day=defaultdict(dict)
    for key,seq in sorted(by(sales,'dated_date').items()):
        seq.sort(key=settle)
        orig=seq[0]
        assert orig['reopening']=='No' and all(r['reopening']=='Yes' for r in seq[1:])
        start=D(key)
        last=min(stop+day,D(orig['maturity_date']))
        first=D(orig['first_int_payment_date'])
        assert all(settle(r)<first and r['spread']==orig['spread'] for r in seq)
        assert first==min([t for t in dates if t>start]+[date(2026,10,31)])
        s=Q(orig['spread'])
        # Keep payment and original-issue clocks fixed in EVERY reopening experiment.
        fixed={}
        for t,old in dates.items():
            if start<=t<last:
                for k in interval(max(start,old+day),t+day):
                    if prev(k)>old:fixed[k]=old
        assert all(fixed.get(t,prev(t))==f for t,f in dates.items() if start<=t<last)
        alt={x:dict(fixed) for x in ('reported','release','fresh')}
        on={settle(r):r for r in seq}
        assert len(on)==len(seq)
        late=[]
        for j,r in enumerate(seq):
            t=settle(r); y=str(t)[:7]; f=fday(r); new=prev(t)
            if j==0:
                assert t==start or prev(t)==f
                continue
            # The no-lock calendar is unchanged on new issues and payments.
            ex=[k for k in interval(f+day,t+day) if prev(k)>f]
            assert (f==new) == (not ex)
            assert not ex or auctions[auctions.index(f)+1]==new
            assert not ex or ex==list(interval(new+day,t+day))
            assert not set(ex).intersection(alt['reported'])
            assert not ex or (t.weekday()==4 and len(ex) in (3,4))
            for k in ex:
                alt['reported'][k]=f
                if k<t:alt['release'][k]=f
            count=len(ex)
            diff=rate(f,s)-rate(new,s)
            assert not diff or count
            a=sum(face(key,rr['issue_date'],y,faces) for rr in seq[:j])
            q=face(key,r['issue_date'],y,faces)
            A=Q(r['currently_outstanding']); N=Q(r['total_accepted'])
            assert abs(a-A)<1000000
            principal=sum(Q(x['total_accepted']) for x in seq[:j])
            d0=a*diff*count/100
            d1=q*diff/100
            # Deltas per $100 on old and incoming units net of accrued-interest receipts.
            line=dict(vintage=key,announcement=r['announcemt_date'],auction=r['auction_date'],
                      settlement=t,order=j,designated=f,latest=new,days=count,
                      designated_high=high[f],latest_high=high[new],
                      designated_tenor=tenor[f],latest_tenor=tenor[new],
                      designated_index=index[f],latest_index=index[new],
                      index_gap_bp=100*(index[f]-index[new]),per_day_diff=diff,
                      older_face=a,new_face=q,announced_old=A,accepted_new=N,
                      accepted_old=principal,per100_invoice_increment=diff*max(0,count-1),
                      per100_coupon_increment=diff*count,older_net=d0,entrant_net=d1,
                      net=d0+d1,absolute=abs(d0+d1),coupon_only=(a+q)*diff*count/100,
                      charge=q*diff*max(0,count-1)/100,
                      pre_only=a*diff*max(0,count-1)/100,day_only=(a+q)*diff/100,
                      next_bill_effective=str(auctions[bisect.bisect_right(auctions,new)]+day),
                      later_invoice=int(j<len(seq)-1),daily_panel=int((key,t) in days))
            assert line['net']==line['coupon_only']-line['charge']==line['pre_only']+line['day_only']
            ev.append(line); late.append(line)
        # Invoice is measured up to but excluding settlement. Posted daily data
        # include the day starting at start_of_accrual_period.
        curs={nm:Q(0) for nm in alt}
        for k in interval(start,last):
            if k in dates:curs={nm:Q(0) for nm in alt}
            if k in on:
                sale=on[k]; v=sale['accrued_int_per100']
                if v!='null':
                    assert Q(v)==curs['reported'],(key,k,v,curs)
                    invoice.append(dict(vintage=key,settlement=k,reopening=sale['reopening'],
                                        official=Q(v),**curs))
                else:
                    assert sale==orig and start==k
            for nm,z in alt.items():
                w=z.get(k,prev(k))
                curs[nm]+=rate(w,s)
                if (key,k) in days:
                    r=days[key,k]
                    if nm=='reported':
                        assert Q(r['accr_int_per_amt'])==100 and D(r['end_of_accrual_period'])==k+day
                        assert D(r['original_issue_date'])==settle(orig)
                        assert Q(r['daily_index'])==index[w]
                        assert Q(r['spread'])==s and Q(r['daily_int_accrual_rate'])==max(0,index[w]+s)
                        assert Q(r['daily_accrued_int'])==rate(w,s)
                        assert Q(r['int_pymt_period_accrued_int'])==curs[nm]
                        same_day[k][key]=index[w]
                    event_sums[nm,'index']+=int(index[w]==Q(r['daily_index']))
                    event_sums[nm,'daily']+=int(rate(w,s)==Q(r['daily_accrued_int']))
                    event_sums[nm,'balance']+=int(curs[nm]==Q(r['int_pymt_period_accrued_int']))
            if k==min(first,last)-day:
                # Only the *difference* is complete for the last vintage.
                assert curs['reported']-curs['fresh']==sum(z['per100_coupon_increment'] for z in late)
        # A single fixed face panel per vintage permits cohort netting.
        month=seq[-1]['issue_date'][:7]
        for j,r in enumerate(seq):
            q=face(key,r['issue_date'],month,faces)
            inc=sum(z['per100_coupon_increment'] for z in late if z['order']>j)
            if j:inc+=late[j-1]['per_day_diff']
            first_period.append(dict(vintage=key,cohort=r['issue_date'],order=j,
                face=q,snapshot_month=month,net_per100=inc,net_dollars=q*inc/100))
    assert len(ev)==104 and len(invoice)==118 and len(days)==sum(map(len,same_day.values()))
    for t,obs in sorted(same_day.items()):
        if len(set(obs.values()))>1:
            diverge=[i for i in obs if obs[i]!=index[prev(t)]]
            assert len(diverge)==1
            i=diverge[0]
            joined.append(dict(date=t,vintage=i,observed_index=obs[i],controls=len(obs)-1,
                         common_other_index=index[prev(t)],gap_bp=100*(obs[i]-index[prev(t)])))
    for name in ('reported','release','fresh'):
        convention.append(dict(calendar=name,field_invoices=sum(r['official']==r[name] for r in invoice),
             reopening_invoices=sum(r['official']==r[name] and r['reopening']=='Yes' for r in invoice),
             index=event_sums[name,'index'],day=event_sums[name,'daily'],
             running=event_sums[name,'balance']))
    for f,rr in [('events',ev),('invoices',invoice),('cohorts',first_period),
                 ('paired',joined),('conventions',convention)]:
        put(f,rr)
    print('Invoices and daily rows:',len(invoice),len(ds))
    print('Reopenings, skipped fixings and nonzero accrual gaps:',len(ev),
          sum(x['days']>0 for x in ev),sum(x['absolute']>0 for x in ev))
    print('Matched days with different indexes:',len(joined))
    return ev,first_period,invoice,joined
if __name__=='__main__':check()
