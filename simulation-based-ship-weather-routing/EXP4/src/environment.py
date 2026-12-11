import json
import itertools
from pathlib import Path
import numpy as np
import netCDF4 as nc
from scipy.interpolate import RegularGridInterpolator
from common import ROOT,atomic_json,digest

FIELDS={'uo':'CEMES','vo':'CEMES','VHM0':'CEMES - 2','VMDR':'CEMES - 2','VTM10':'CEMES - 2','u10':'ERA5','v10':'ERA5'}
def prepare(c):
    cache=ROOT/'cache/environment'; cache.mkdir(parents=True,exist_ok=True)
    sources=[]; specs={}
    for folder in sorted(set(FIELDS.values())):
        files=list((Path(c['source_root'])/'Dane ERA5 CEMES'/folder).glob('*.nc'))
        if len(files)!=1: raise ValueError(f'Expected exactly one NetCDF: {folder}')
        p=files[0]; sources.append({'path':str(p),'size':p.stat().st_size,'mtime_ns':p.stat().st_mtime_ns})
        with nc.Dataset(p) as ds:
            tn='time' if 'time' in ds.variables else 'valid_time'
            tv=ds[tn]; dates=nc.num2date(tv[:],tv.units,only_use_cftime_datetimes=False)
            t=np.array([np.datetime64(str(d),'s').astype(float) for d in dates])
            lat=np.asarray(ds['latitude'][:]); lon=np.asarray(ds['longitude'][:])
            for field,sub in FIELDS.items():
                if sub!=folder: continue
                v=ds[field]; a=np.ma.filled(v[:].astype(np.float32),np.nan)
                if a.ndim==4: a=a[:,0]
                y=lat.copy(); x=lon.copy()
                if y[0]>y[-1]: y=y[::-1]; a=a[:,::-1,:]
                if x[0]>x[-1]: x=x[::-1]; a=a[:,:,::-1]
                names=[field]
                arrays=[a]
                if field=='VMDR': names=['wave_sin','wave_cos']; arrays=[np.sin(np.deg2rad(a)),np.cos(np.deg2rad(a))]
                for name,values in zip(names,arrays):
                    np.save(cache/f'{name}.npy',values)
                    specs[name]={'t':t.tolist(),'lat':y.tolist(),'lon':x.tolist(),'units':getattr(v,'units',''),'source':str(p)}
                    np.save(cache/f'{name}_persistent_mask.npy',np.all(~np.isfinite(values),axis=0))
    atomic_json(cache/'metadata.json',{'sources':sources,'fields':specs,'hash':digest(sources)})
    return cache

class Environment:
    def __init__(self,cache=None):
        cache=Path(cache or ROOT/'cache/environment'); self.meta=json.loads((cache/'metadata.json').read_text()); self.fields={}; self.masks={}
        for k,s in self.meta['fields'].items():
            axes=tuple(np.array(s[n]) for n in ['t','lat','lon'])
            self.fields[k]=RegularGridInterpolator(axes,np.load(cache/f'{k}.npy',mmap_mode='r'),bounds_error=False,fill_value=np.nan)
            self.masks[k]=RegularGridInterpolator(axes[1:],np.load(cache/f'{k}_persistent_mask.npy',mmap_mode='r'),method='nearest',bounds_error=False,fill_value=0)
        specs=list(self.meta['fields'].values())
        self.bounds={n:(max(min(s[n]) for s in specs),min(max(s[n]) for s in specs)) for n in ['t','lat','lon']}
        # Reuse exact SciPy cell indices/weights for fields on identical grids.
        self._dynamic_groups=[]
        for key in ['uo','vo','VHM0','wave_sin','wave_cos']:
            interpolator=self.fields[key]
            for group in self._dynamic_groups:
                if all(np.array_equal(a,b) for a,b in zip(group['interpolator'].grid,interpolator.grid)):
                    group['names'].append(key); break
            else:
                self._dynamic_groups.append({'interpolator':interpolator,'names':[key]})
        for group in self._dynamic_groups:
            group['mask']=np.logical_or.reduce([self.masks[k].values>0.5 for k in group['names']])

    def sample_dynamics(self,t,lon,lat,scenario='full'):
        """Same trilinear arithmetic as SciPy; omit unused wind and period fields.

        Grouping changes neither grids nor arithmetic order. _find_indices is
        from the pinned, verified SciPy runtime; generic sample remains available.
        """
        t,lon,lat=np.broadcast_arrays(t,lon,lat)
        pts=np.column_stack([t.ravel(),lat.ravel(),lon.ravel()]).astype(float,copy=False)
        nan=np.isnan(pts).any(axis=1); vals={}; missing=np.zeros(len(pts),dtype=bool); land=np.zeros(len(pts),dtype=bool)
        for group in self._dynamic_groups:
            interpolator=group['interpolator']; axes=interpolator.grid
            indices,distances=interpolator._find_indices(pts.T)
            outside=np.zeros(len(pts),dtype=bool); spatial_out=np.zeros(len(pts),dtype=bool)
            for dim,axis in enumerate(axes):
                bad=(pts[:,dim]<axis[0])|(pts[:,dim]>axis[-1]); outside|=bad
                if dim: spatial_out|=bad
            # Exact nearest-neighbour tie rule and zero fill of original masks.
            nearest=tuple(np.where(d<=.5,i,i+1) for i,d in zip(indices[1:],distances[1:]))
            mask=group['mask'][nearest].copy(); mask[spatial_out|np.isnan(pts[:,1:]).any(axis=1)]=False; land|=mask
            values=[np.zeros(len(pts),dtype=float) for _ in group['names']]
            choices=[((i,1-d),(i+1,d)) for i,d in zip(indices,distances)]
            for corner in itertools.product(*choices):
                index,weights=zip(*corner); weight=np.array([1.])
                for w in weights: weight=weight*w
                for j,key in enumerate(group['names']):
                    values[j]=values[j]+np.asarray(self.fields[key].values[index])*weight
            for key,value in zip(group['names'],values):
                value[outside|nan]=np.nan; missing|=~np.isfinite(value); vals[key]=value.reshape(t.shape)
        outside=np.zeros(t.shape,dtype=bool)
        for key,a in [('t',t),('lat',lat),('lon',lon)]:
            lower,upper=self.bounds[key]; outside|=(a<lower)|(a>upper)
        vals.update(outside=outside,land_mask_proxy=land.reshape(t.shape),missing=missing.reshape(t.shape))
        if scenario=='waves': vals['uo']=np.zeros(t.shape); vals['vo']=np.zeros(t.shape)
        elif scenario=='currents': vals['VHM0']=np.zeros(t.shape)
        elif scenario!='full': raise ValueError(scenario)
        return vals
    def sample(self,t,lon,lat,scenario='full'):
        t,lon,lat=np.broadcast_arrays(t,lon,lat); pts=np.column_stack([t.ravel(),lat.ravel(),lon.ravel()])
        vals={k:f(pts).reshape(t.shape) for k,f in self.fields.items()}
        outside=np.zeros(t.shape,dtype=bool)
        for n,a in [('t',t),('lat',lat),('lon',lon)]:
            lo,hi=self.bounds[n]; outside|=(a<lo)|(a>hi)
        missing=np.zeros(t.shape,dtype=bool); land=np.zeros(t.shape,dtype=bool)
        # Same wet-domain requirement for all experimental scenarios.
        for k in ['uo','vo','VHM0','wave_sin','wave_cos']:
            missing|=~np.isfinite(vals[k]); land|=self.masks[k](pts[:,1:]).reshape(t.shape)>0.5
        vals['outside']=outside; vals['land_mask_proxy']=land; vals['missing']=missing
        if scenario=='waves': vals['uo']=np.zeros(t.shape); vals['vo']=np.zeros(t.shape)
        elif scenario=='currents': vals['VHM0']=np.zeros(t.shape)
        elif scenario!='full': raise ValueError(scenario)
        return vals
