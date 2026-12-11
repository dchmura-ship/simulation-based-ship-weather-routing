"""Compiled reference physics and adaptive Dormand-Prince 5(4).

Butcher/dense-output coefficients from scipy.integrate.RK45 (Dormand-Prince,
Shampine). No fastmath, no random generation in workers, no cross-lane reductions.
"""
import math
import numpy as np
from numba import njit
from scipy.integrate import RK45
A=RK45.A.copy();B=RK45.B.copy();C=RK45.C.copy();E=RK45.E.copy();P=RK45.P.copy()

@njit(cache=True,nogil=True)
def sample(t,lon,lat,axes,grid,constant,w,phase,amp):
    out=np.zeros(6)
    if constant:
        for channel in range(6):out[channel]=grid[channel][0,0,0]
    else:
        q=np.array([t,lat,lon]);idx=np.empty(3,np.int64);fr=np.empty(3)
        for channel in range(6):
            for j in range(3):
                a=axes[3*channel+j]
                if not math.isfinite(q[j]) or q[j]<a[0] or q[j]>a[-1]:return out,3 if j==0 else 4
                i=min(max(np.searchsorted(a,q[j],side='right')-1,0),len(a)-2)
                idx[j]=i;fr[j]=(q[j]-a[i])/(a[i+1]-a[i])
            for bits in range(8):
                a=bits&1;b=(bits>>1)&1;c=(bits>>2)&1
                weight=(fr[0] if a else 1-fr[0])*(fr[1] if b else 1-fr[1])*(fr[2] if c else 1-fr[2])
                v=grid[channel][idx[0]+a,idx[1]+b,idx[2]+c]
                if not math.isfinite(v):
                    if weight>1e-14:return out,5
                else:out[channel]+=weight*v
    if out[3]*out[3]+out[4]*out[4]<1e-12 or out[5]<=0:return out,6
    e=np.array([out[0],out[1],out[2],math.atan2(out[3],out[4]),out[5]])
    coords=np.array([t-1769904000.,(lon-15)*6371000*math.cos(math.radians(55))*math.pi/180,(lat-55)*6371000*math.pi/180])
    for channel in range(3):
        if amp[channel]!=0:
            z=0.
            for mode in range(w.shape[1]):
                angle=phase[channel,mode]
                for j in range(3):angle+=coords[j]*w[channel,mode,j]
                z+=math.cos(angle)
            z*=math.sqrt(2/w.shape[1])
            if channel==0:e[0]*=math.exp(amp[0]*z-.5*amp[0]**2)
            else:e[channel]+=amp[channel]*z
    return e,0

@njit(cache=True,nogil=True)
def force(power,v,m):
    q=max(power,0.)*m[3]/(2*m[1]*m[2]);vi=np.cbrt(q)
    for _ in range(8):
        df=(v+vi)*(v+3*vi)
        if df>0:vi=max(0.,vi-(vi*(v+vi)**2-q)/df)
    return 2*m[1]*m[2]*vi*(v+vi)

@njit(cache=True,nogil=True)
def rhs(t,y,u,m,geo,axes,grid,constant,w,phase,amp):
    e,err=sample(geo[4]+t,geo[0]+y[0]/geo[2],geo[1]+y[1]/geo[3],axes,grid,constant,w,phase,amp)
    dy=np.zeros(6)
    if err:return dy,e,err
    v=y[2];heading=y[3]
    resistance=0.
    if math.cos(e[3]-heading)>=math.cos(math.pi/4):resistance=m[1]*9.80665*e[0]**2*m[10]/16*math.sqrt(m[10]/m[11])
    dy[0]=v*math.sin(heading)+e[1];dy[1]=v*math.cos(heading)+e[2]
    dy[2]=(force(u[1]*m[5],v,m)-m[4]*v*abs(v)-resistance)/m[0]
    dy[3]=y[4];dy[4]=(m[8]*max(v,0.)/m[6]*u[0]-y[4])/m[7]
    dy[5]=(e[0]/m[13])**2
    return dy,e,0

@njit(cache=True,nogil=True)
def dense(y,q,h,z):
    result=y.copy()
    for j in range(6):result[j]+=h*z*(q[j,0]+z*(q[j,1]+z*(q[j,2]+z*q[j,3])))
    return result

@njit(cache=True,nogil=True)
def distance2(y,q,h,z,target):
    p=dense(y,q,h,z)
    return (p[0]-target[0])**2+(p[1]-target[1])**2

@njit(cache=True,nogil=True)
def arrival(y,q,h,target,radius):
    # Subdivide the short, smooth dense arc, minimize distance in each interval,
    # then bisect the first entry. Handles entry+exit inside a single step.
    earliest=2.;minimum=1e300
    for part in range(8):
        lo=part/8.;hi=(part+1)/8.;left=lo;right=hi
        for _ in range(32):
            a=left+(right-left)/3;b=right-(right-left)/3
            if distance2(y,q,h,a,target)<distance2(y,q,h,b,target):right=b
            else:left=a
        mid=(left+right)/2
        dl=distance2(y,q,h,lo,target);dm=distance2(y,q,h,mid,target);dr=distance2(y,q,h,hi,target)
        minimum=min(minimum,dl,dm,dr)
        if dl<=radius*radius:return lo,minimum
        if min(dm,dr)<=radius*radius:
            right=mid if dm<=radius*radius else hi;left=lo
            for _ in range(48):
                mid=(left+right)/2
                if distance2(y,q,h,mid,target)<=radius*radius:right=mid
                else:left=mid
            return (left+right)/2,minimum
    return earliest,minimum

@njit(cache=True,nogil=True)
def voyage(controls,initial,geo,target,horizon,hold,max_step,radius,m,atol,rtol,axes,grid,constant,w,phase,amp,trace):
    y=np.zeros(6);y[:5]=initial;t=0.;shaft=0.;fuel=0.;screen=0.;minimum=np.linalg.norm(target)
    status=0;steps=0;rejected=0;h=max_step;history=np.empty((100000 if trace else 1,14));nh=0
    for i in range(len(controls)):
        if not np.isfinite(controls[i]).all():status=7;break
        if abs(controls[i,0])>m[14]+1e-12:status=8;break
        if controls[i,1]<0 or controls[i,1]>1:status=9;break
    if minimum<=radius and status==0:status=1
    while status==0 and t<horizon-1e-8:
        if steps+rejected>2000000:status=10;break
        k=min(int((t+1e-8)/hold),len(controls)-1);u=controls[k]
        h=min(h,max_step,(k+1)*hold-t,horizon-t)
        if h<1e-8:status=10;break
        K=np.zeros((7,6));err=0
        K[0],e,err=rhs(t,y,u,m,geo,axes,grid,constant,w,phase,amp)
        if err:status=err;break
        for stage in range(1,6):
            yy=y.copy()
            for j in range(6):
                for s in range(stage):yy[j]+=h*A[stage,s]*K[s,j]
            K[stage],es,err=rhs(t+C[stage]*h,yy,u,m,geo,axes,grid,constant,w,phase,amp)
            if err:break
        nxt=y.copy()
        if not err:
            for j in range(6):
                for s in range(6):nxt[j]+=h*B[s]*K[s,j]
            K[6],end_e,err=rhs(t+h,nxt,u,m,geo,axes,grid,constant,w,phase,amp)
        if err:
            # Reject a stage outside the data domain; a smaller step may arrive
            # before the boundary. Only report domain failure at the boundary.
            if h>1e-4:h*=.5;rejected+=1;continue
            status=err;break
        error=0.
        for j in range(6):
            v=0.
            for s in range(7):v+=h*E[s]*K[s,j]
            error=max(error,abs(v)/(atol[j]+rtol*max(abs(y[j]),abs(nxt[j]))))
        if not np.isfinite(nxt).all() or not math.isfinite(error):status=10;break
        if error>1:
            h*=max(.1,.9*error**(-.2));rejected+=1;continue
        # Independently bound unresolved curvature in the physical trajectory.
        q=np.zeros((6,4))
        for j in range(6):
            for col in range(4):
                for s in range(7):q[j,col]+=K[s,j]*P[s,col]
        z=2.;d2=min((y[0]-target[0])**2+(y[1]-target[1])**2,(nxt[0]-target[0])**2+(nxt[1]-target[1])**2)
        if math.sqrt(d2)<radius+max(abs(y[2]),abs(nxt[2]),m[9])*h+10:
            z,d2=arrival(y,q,h,target,radius)
        actual=h
        if z<=1:actual=h*z;nxt=dense(y,q,h,z)
        if nxt[2]<0:status=11;break
        if nxt[2]>m[9]:status=12;break
        _,event_e,event_err=rhs(t+actual,nxt,u,m,geo,axes,grid,constant,w,phase,amp)
        if event_err:status=event_err;break
        minimum=min(minimum,math.sqrt(max(0.,d2)))
        y=nxt;t+=actual;steps+=1
        energy=u[1]*m[5]*actual/1e6;shaft+=energy;fuel+=(energy/3.6+m[15]*actual/3600)*m[16]
        if e[0]>2.25*math.sqrt(m[12]/100) or 9.80665*e[4]**2/(2*math.pi)>m[12]*.5:screen+=actual
        if trace:
            if nh>=len(history):status=10;break
            history[nh,0]=0;history[nh,1]=t;history[nh,2:7]=y[:5];history[nh,7:9]=u;history[nh,9:14]=event_e;nh+=1
        if z<=1:status=1;minimum=radius;break
        h=min(max_step,h*min(5.,.9*max(error,1e-12)**(-.2)))
    if status==0:status=2
    summary=np.array([float(status),t,fuel,shaft,y[5],minimum,screen/max(t,1),float(steps),float(rejected)])
    return summary,y[:5],history[:nh]
