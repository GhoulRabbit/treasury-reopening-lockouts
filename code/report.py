"""Totals, weights and sensitivity tables. No price responses or discounting."""
from decimal import Decimal as D
from audit import rows
from rebuild import put, by
def S(rs,k):return sum(D(r[k]) for r in rs)
def G(rs,k):return sum(abs(D(r[k])) for r in rs)
def report():
    events=rows('events','results')
    cohorts=rows('cohorts','results')
    bd=rows('bounds','results')
    days=rows('daily')
    pairs=rows('paired','results')
    sales=rows('sales')
    issues=by(sales,'dated_date')
    books=by(cohorts,'vintage')
    candidates=[r for r in events if int(r['days'])]
    nz=[r for r in events if D(r['absolute'])]
    assert len(issues)==51 and len(events)==104 and len(candidates)==33 and len(nz)==29
    assert all(r['announcement']<r['latest'] for r in candidates)
    assert [r['settlement'] for r in candidates if r['auction']<=r['latest']]==['2019-12-27']
    assert len(pairs)==sum(int(r['days']) for r in nz if int(r['daily_panel']))==14
    assert sum(int(r['controls']) for r in pairs)==42
    assert all(any(x['vintage']==r['vintage'] and x['latest']<r['date']<=x['settlement'] for x in nz) for r in pairs)
    assert [len({d['original_dated_date'] for d in days}),len(days)]==[7,2348]
    assert max(abs(D(r['older_face'])-D(r['announced_old'])) for r in events)==488700
    tables=[]
    for name,items in [('all',events),('through2025',[r for r in events if r['settlement']<'2026']),
                     ('2026Q1to3',[r for r in events if r['settlement']>='2026']),
                     ('known_preauction',[r for r in candidates if r['latest']<r['auction']]),
                     ('late_fixing',[r for r in candidates if r['latest']>=r['auction']]),
                     ('daily_panel',[r for r in events if int(r['daily_panel'])]),
                     ('other',[r for r in events if not int(r['daily_panel'])]),
                     ('next_invoice_or_panel',[r for r in nz if int(r['daily_panel']) or int(r['later_invoice'])]),
                     ('final_unseen',[r for r in nz if not int(r['daily_panel']) and not int(r['later_invoice'])]),
                     ('three',[r for r in events if r['days']=='3']),('four',[r for r in events if r['days']=='4'])]:
        tables.append(dict(sample=name,rows=len(items),cross=sum(int(r['days'])>0 for r in items),
                   nonzero=sum(D(r['absolute'])!=0 for r in items),
                   positive=sum(D(r['net'])>0 for r in items),
                   principal=S(items,'older_face')+S(items,'new_face'),
                   **{f'{k}_{which}':f(items,k) for k in
                     ('net','older_net','entrant_net','coupon_only','charge','pre_only','day_only')
                     for which,f in [('signed',S),('gross',G)]}))
    put('totals',tables)
    variants=[]
    miss={r['vintage'] for r in bd if int(r['missing_active_endpoint'])}
    for method in ('month','final','awards','announced_plus_award','offering'):
        rec=[]
        for r in events:
            v=r['vintage']; j=int(r['order']); k=int(r['days']); d=D(r['per_day_diff'])/100
            if method=='month':L,q=D(r['older_face']),D(r['new_face'])
            if method=='final':L,q=S(books[v][:j],'face'),D(books[v][j]['face'])
            if method=='awards':L,q=D(r['accepted_old']),D(r['accepted_new'])
            if method=='announced_plus_award':L,q=D(r['announced_old']),D(r['accepted_new'])
            if method=='offering':L,q=S(issues[v][:j],'offering_amt'),D(issues[v][j]['offering_amt'])
            x=(k*L+q)*d
            y=(k-1)*L*d if v in miss and not int(r['later_invoice']) else x
            rec.append(dict(vintage=v,net=x,older=k*L*d,low=min(x,y),high=max(x,y)))
        worst,leave=max((S(rec,'high')-S(g,'high'),v) for v,g in by(rec,'vintage').items())
        variants.append(dict(weights=method,net=S(rec,'net'),gross=G(rec,'net'),older=G(rec,'older'),
            low=S(rec,'low'),high=S(rec,'high'),worst_removal=leave,upper_excluding_one=worst))
    put('weights',variants)
    assert variants[1]['net']==S(cohorts,'net_dollars')==S(bd,'point')
    assert variants[1]['low']==S(bd,'low') and variants[1]['high']==S(bd,'high')
    print('Cohort gross',G(cohorts,'net_dollars'),'vintage gross',G(bd,'point'))
    print('Event gross and signed',G(events,'net'),S(events,'net'))
    print('Gross per $100 of incumbent plus new principal, affected events',
          G(events,'net')*100/(S(nz,'older_face')+S(nz,'new_face')))
    print('Positive/negative events',sum(D(r['net'])>0 for r in nz),sum(D(r['net'])<0 for r in nz))
if __name__=='__main__':report()
