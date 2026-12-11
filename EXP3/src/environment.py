"""Strict UTC interpolation and query-order-independent synthetic perturbations."""
import numpy as np
from common import rng

class Grid:
    def __init__(self,axes,values):
        self.axes=[np.asarray(a,dtype=float) for a in axes]; self.values=np.asarray(values)
        if self.values.shape[:3]!=tuple(map(len,self.axes)): raise ValueError('shape')
        if any(len(a)<2 or np.any(np.diff(a)<=0) for a in self.axes): raise ValueError('duplicate_or_unsorted_axis')
    def sample(self,q):
        q=np.atleast_2d(q); n=len(q); status=np.full(n,'ok',object)
        idx=[]; frac=[]
        for j,a in enumerate(self.axes):
            bad=(q[:,j]<a[0])|(q[:,j]>a[-1])|~np.isfinite(q[:,j])
            status[bad]='outside_time' if j==0 else 'outside_domain'
            i=np.clip(np.searchsorted(a,q[:,j],side='right')-1,0,len(a)-2)
            idx.append(i); frac.append((q[:,j]-a[i])/(a[i+1]-a[i]))
        out=np.zeros((n,*self.values.shape[3:])); missing=np.zeros(n,bool)
        for bits in range(8):
            bs=[(bits>>j)&1 for j in range(3)]
            w=np.prod([frac[j] if bs[j] else 1-frac[j] for j in range(3)],axis=0)
            v=self.values[tuple(idx[j]+bs[j] for j in range(3))]
            valid=np.isfinite(v)
            missing|=(w>1e-14)&(~valid if v.ndim==1 else np.any(~valid,axis=tuple(range(1,v.ndim))))
            weight=w.reshape((n,)+(1,)*(v.ndim-1))
            out+=weight*np.where(valid,v,0)
        status[(status=='ok')&missing]='missing_data'
        out[status!='ok']=np.nan
        return out,status

class Environment:
    def __init__(self,config):
        import xarray as xr
        self.fields={}; self.metadata={}
        for kind,vs in [('currents',['uo','vo']),('waves',['VHM0','VMDR','VTM10']),('wind',['u10','v10'])]:
            with xr.open_dataset(config['data'][kind],engine='h5netcdf') as ds:
                tn='time' if 'time' in ds.coords else 'valid_time'
                for v in vs:
                    if v not in ds: continue
                    a=ds[v]
                    if 'depth' in a.dims: a=a.isel(depth=int(np.argmin(np.abs(ds.depth.values))))
                    a=a.transpose(tn,'latitude','longitude').sortby([tn,'latitude','longitude'])
                    axes=[a[tn].values.astype('datetime64[ns]').astype('int64')/1e9,a.latitude.values,a.longitude.values]
                    values=a.values
                    if v=='VMDR':
                        self.fields['dir_sin']=Grid(axes,np.sin(np.deg2rad(values)))
                        self.fields['dir_cos']=Grid(axes,np.cos(np.deg2rad(values)))
                    else: self.fields[v]=Grid(axes,values)
        if not all(v in self.fields for v in ['uo','vo','VHM0','VTM10','dir_sin','dir_cos']): raise ValueError('Required environment variables missing')
        names=['VHM0','uo','vo','dir_sin','dir_cos','VTM10'];base=self.fields[names[0]]
        self.combined=None
        if all(all(np.array_equal(a,b) for a,b in zip(base.axes,self.fields[name].axes)) for name in names):
            self.combined=Grid(base.axes,np.stack([self.fields[name].values for name in names],axis=-1))
            for j,name in enumerate(names):self.fields[name].values=self.combined.values[...,j]
    def sample(self,t,lon,lat,field=None):
        q=np.column_stack([t,lat,lon]); out=[]; status=np.full(len(q),'ok',object)
        if self.combined is not None:
            z,status=self.combined.sample(q);sn=z[:,3];cs=z[:,4];period=z[:,5]
            values=np.column_stack([z[:,:3],np.arctan2(sn,cs),period])
            ambiguous=(sn*sn+cs*cs<1e-12)|(period<=0);status[(status=='ok')&ambiguous]='invalid_wave_direction_or_period'
            if field is not None:values=field.apply(t,lon,lat,values)
            return values,status
        for name in ['VHM0','uo','vo']:
            v,s=self.fields[name].sample(q); out.append(v); status[(status=='ok')&(s!='ok')]=s[(status=='ok')&(s!='ok')]
        values=np.column_stack(out)
        sn,se=self.fields['dir_sin'].sample(q);cs,ce=self.fields['dir_cos'].sample(q);period,pe=self.fields['VTM10'].sample(q)
        for err in [se,ce,pe]:status[(status=='ok')&(err!='ok')]=err[(status=='ok')&(err!='ok')]
        ambiguous=(sn*sn+cs*cs<1e-12)|(period<=0);status[(status=='ok')&ambiguous]='invalid_wave_direction_or_period'
        values=np.column_stack([values,np.arctan2(sn,cs),period])
        if field is not None: values=field.apply(t,lon,lat,values)
        return values,status
    def diagnostics(self,t,lon,lat):
        q=np.column_stack([t,lat,lon]); result={}
        for k,g in self.fields.items(): result[k]=g.sample(q)[0]
        if 'dir_sin' in result: result['VMDR']=np.rad2deg(np.arctan2(result.pop('dir_sin'),result.pop('dir_cos')))%360
        return result

class ConstantEnvironment:
    def __init__(self,h=1,u=0,v=0,direction_deg=0,period_s=5): self.values=np.array([h,u,v,np.deg2rad(direction_deg),period_s],float)
    def sample(self,t,lon,lat,field=None):
        a=np.tile(self.values,(len(np.atleast_1d(t)),1))
        if field is not None: a=field.apply(t,lon,lat,a)
        return a,np.full(len(a),'ok',object)

class Perturbation:
    """Stationary random Fourier field, length 30 km, time 3 h; no mutable RNG."""
    def __init__(self,namespace,case_id,restart,scenario,amplitudes,modes=24):
        self.amp=np.asarray(amplitudes,float); r=rng(namespace,case_id,restart,scenario)
        self.w=r.normal(size=(3,modes,3))/np.array([10800,30000,30000])
        self.phase=r.uniform(0,2*np.pi,(3,modes)); self.modes=modes
    def apply(self,t,lon,lat,values):
        if np.all(self.amp==0): return values.copy()
        # Fixed geographic origin and absolute UTC: same realization on every route.
        coords=np.column_stack([np.asarray(t)-1769904000,(np.asarray(lon)-15)*6371000*np.cos(np.deg2rad(55))*np.pi/180,(np.asarray(lat)-55)*6371000*np.pi/180])
        z=np.sqrt(2/self.modes)*np.cos(np.einsum('nj,cmj->ncm',coords,self.w)+self.phase).sum(axis=2)
        a=values.copy(); a[:,0]*=np.exp(self.amp[0]*z[:,0]-.5*self.amp[0]**2)
        a[:,1:3]+=z[:,1:]*self.amp[1:]
        return a
