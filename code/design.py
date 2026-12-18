"""Exact stress games and a separate finite-tree LP check.

One unit shock is 1 bp a year (0.01/360 dollars per $100 per day).
The controls adjust the common coupon cumulatively. Every later buyer pays
for earlier corrections; the incoming tranche at a decision does not.
"""
from fractions import Fraction as F
from itertools import accumulate, product
from decimal import Decimal as D
from math import sqrt
from rebuild import put,by
from audit import rows
def money(x):return (D(x.numerator)/x.denominator).quantize(D('0.000001'))
def value(a,b,f,c,P,Q):
    """Two nonzero dates, optional passive face f in between."""
    a,b=max(a,b),min(a,b)
    C=min(c,a+b+f)
    H=C-f
    d=a-b
    gain=(H-d)*min(P/2,H*Q/(H+d)) if H>d else 0
    return b*P+C*Q-gain
def first(a,b,f,c,x,Q):
    if x<0:return -first(a,b,f,c,-x,Q)
    if a<b:return x-first(b,a,f,c,x,Q)
    H=min(c-f,a+b)
    d=a-b
    return (H-d)*min(x/(2*H),Q/(H+d)) if H>d else F(0)
def second(a,b,f,c,x,t,y):
    """Second control. A minimizing point is a feasible kink or an endpoint."""
    choices={t,t+y,0,x}
    def loss(u):
        return a*abs(u)+b*abs(u-x)+f*abs(u-t)+c*abs(u-t-y)
    u=min((u for u in choices if min(t,t+y)<=u<=max(t,t+y)),key=lambda u:(loss(u),u))
    return u-t
def absrule(q,B,shocks):
    # Include zero-cap windows and all their principal in the calculations.
    act=[j for j,p in enumerate(B,1) if p]
    z=[F(0)]*len(B)
    if not act:return z,F(0)
    i=act[0]
    a=sum(q[:i]); b=q[i]; P=B[i-1]; x=shocks[i-1]
    if len(act)==1:
        z[i-1]=x if a<b else F(0)
        return z,min(a,b)*P
    assert len(act)==2
    j=act[1]
    f=sum(q[i+1:j]); c=q[j]; Q=B[j-1]; y=shocks[j-1]
    t=z[i-1]=first(a,b,f,c,x,Q)
    z[j-1]=second(a,b,f,c,x,t,y)
    return z,value(a,b,f,c,P,Q)
def outcomes(q,b,z):
    assert len(q)==len(b)+1==len(z)+1
    e=[sum(z[max(0,i-1):])-x for i,x in enumerate([F(0)]+list(b))]
    return sum(w*abs(d) for w,d in zip(q,e)),sum(w*d*d for w,d in zip(q,e)),sum(w*d for w,d in zip(q,e))
def neutral(q,b):
    W=list(accumulate(q))
    return [q[j]*x/W[j] for j,x in enumerate(b,1)]
def l2(q,B):
    W=list(accumulate(q))
    return sum(q[j]*W[j-1]*x*x/W[j] for j,x in enumerate(B,1))
def paths(B,grid=(-1,0,1)):
    return product(*[tuple(i*c for i in grid) if c else (F(0),) for c in B])
def treelp(q,B):
    """Independent LP. One decision per visible prefix. Faces are scaled."""
    import numpy as np
    from scipy.optimize import linprog
    w=sum(q)
    bounds=[(0,None)]
    controls={}
    leaves=list(paths(B))
    # Budget is the worst weighted absolute error per unit of face.
    for path in leaves:
        for j,x in enumerate(path,1):
            p=path[:j]
            if p not in controls:
                controls[p]=len(bounds)
                bounds.append((min(0,float(x)),max(0,float(x))))
    dim=len(bounds)
    bounds += [(0,None)]*(len(q)*len(leaves))
    A=[];rhs=[]; objective=np.zeros(len(bounds));objective[0]=1
    for l,path in enumerate(leaves):
        tot=-objective.copy()
        for i,m in enumerate(q):
            k=dim+l*len(q)+i
            tot[k]=float(m/w)
            r=np.zeros(len(bounds))
            for j in range(max(1,i),len(q)):r[controls[path[:j]]]=1
            x=0 if i==0 else float(path[i-1])
            for sign in (1,-1):
                v=r*sign; v[k]=-1
                A.append(v);rhs.append(sign*x)
        A.append(tot);rhs.append(0)
    sol=linprog(objective,A_ub=A,b_ub=rhs,bounds=bounds,method='highs')
    assert sol.success,sol.message
    return sol.fun
def check_extra():
    """Independent verification including mass dominance and reflection."""
    trials=0
    grid=tuple(F(k,4) for k in range(-4,5))
    for a,b,f,c in product((1,4),(1,4),(0,2,6),(1,3,12)):
        for P,Q in ((1,1),(1,5),(5,1)):
            # A zero-size intervening cohort is simply retained at weight zero.
            q=list(map(F,[a,b,f,c]));B=list(map(F,[P,0,Q]))
            v=value(*q,B[0],B[2])
            assert abs(float(v/sum(q))-treelp(q,B))<1e-7
            seen=F(0)
            for x in paths(B,grid):
                z,w=absrule(q,B,x)
                assert v==w and all(min(0,u)<=y<=max(0,u) for u,y in zip(x,z))
                seen=max(seen,outcomes(q,x,z)[0])
            assert v==seen
            trials+=1
    print('Additional two-window games (LP and 81 exact paths each)',trials)
def run():
    co=by(rows('cohorts','results'),'vintage')
    ev=by(rows('events','results'),'vintage')
    rec=[]; real=[]; total={}; active=0
    for v,g in ev.items():
        q=[F(r['face']) for r in co[v]]
        W=sum(q)
        # Fractions of a daily 1 bp shock that appear on the frozen invoice.
        k=[int(r['days']) for r in g]
        B=[F(max(n-1,0)) for n in k]
        m=sum(x>0 for x in B)
        best=l2(q,B)
        maxima={'convention':F(0),'release':F(0),'zero':F(0),'neutral':F(0),'optimal':F(0)}
        sq=dict(maxima)
        for path in paths(B):
            ctl={ 'convention':[x*n/(n-1) if n else F(0) for x,n in zip(path,k)],
                    'release':path,'zero':[F(0)]*len(k),'neutral':neutral(q,path)}
            ctl['optimal'],opt=absrule(q,B,path)
            for name,z in ctl.items():
                l,s,h=outcomes(q,path,z)
                maxima[name]=max(maxima[name],l)
                sq[name]=max(sq[name],s)
                if name=='neutral':assert h==0
                if name=='optimal':assert l<=opt
        assert sq['neutral']==best and maxima['optimal']==opt
        lp=treelp(q,B)
        assert abs(float(opt/W)-lp)<1e-7,(v,opt/W,lp)
        scale=36000*100
        obj={nm:x/scale for nm,x in maxima.items()}
        for nm,x in obj.items():total[nm]=total.get(nm,0)+x
        # sqrt(W*quadratic loss)/100 is the face-scaled RMS in dollars.
        rec.append(dict(vintage=v,windows=m,total_face=int(W),
                    **{nm:money(x) for nm,x in obj.items()},
                    rms_convention=round(sqrt(W*sq['convention'])/scale,6),
                    rms_optimal=round(sqrt(W*best)/scale,6),
                    lp_abs_check=round(float(W)*lp/scale,6)))
        # Historical replay uses the observed invoice shocks, not the stress rule's caps.
        shocks=[F(r['per100_invoice_increment']) for r in g]
        ctrl={'convention':[F(r['per100_coupon_increment']) for r in g],
              'release':shocks,'zero':[F(0)]*len(k),'neutral':neutral(q,shocks)}
        for name,z in ctrl.items():
            l,s,h=outcomes(q,shocks,z)
            if name=='convention':
                assert h/100==sum(F(x['net_dollars']) for x in co[v])
                assert l/100==sum(abs(F(x['net_dollars'])) for x in co[v])
            if name=='neutral':assert not h
            real.append(dict(vintage=v,rule=name,signed=money(h/100),gross=money(l/100),
                          rms=round(sqrt(W*s)/100,6)))
        active+=int(m>0)
    put('stress',rec);put('historical',real)
    print('Vintages, active and two-shock',len(rec),active,sum(r['windows']==2 for r in rec))
    print('Sum of worst gross', {k:str(money(x)) for k,x in total.items()})
    check_extra()
if __name__=='__main__':run()
