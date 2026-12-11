import numpy as np
import xarray as xr
from scipy.interpolate import RegularGridInterpolator
from .common import sha256

class CoverageError(ValueError):
    pass

class Field:
    def __init__(self,axes,values):
        self.axes=tuple(np.asarray(a,float) for a in axes)
        self.values=np.asarray(values,float)
        if self.values.shape!=tuple(len(a) for a in self.axes):raise ValueError('Field shape mismatch')
        if any(len(a)<2 or np.any(np.diff(a)<=0) for a in self.axes):raise ValueError('Axes must be strictly increasing, >=2 points')
        self.fn=RegularGridInterpolator(self.axes,self.values,bounds_error=False,fill_value=np.nan)
    def sample(self,points):
        p=np.atleast_2d(points).astype(float)
        if not np.isfinite(p).all():raise CoverageError('invalid_query')
        for i,a in enumerate(self.axes):
            if np.any((p[:,i]<a[0])|(p[:,i]>a[-1])):
                raise CoverageError('outside_time' if i==0 else 'outside_domain')
        v=self.fn(p)
        if not np.isfinite(v).all():raise CoverageError('missing_data')
        return v

class Environment:
    def __init__(self,config):
        self.fields={};self.metadata={};self.land=None
        for key,variables in [('waves',['VHM0']),('currents',['uo','vo'])]:
            path=config[key]
            with xr.open_dataset(path) as ds:
                info=dict(path=path,sha256=sha256(path),variables={},coordinates={})
                for name in ['time','latitude','longitude']:
                    arr=ds[name].values
                    info['coordinates'][name]=dict(min=str(arr.min()),max=str(arr.max()),count=len(arr),increments=[str(x) for x in np.unique(np.diff(arr))],units=ds[name].attrs.get('units',ds[name].encoding.get('units')))
                for var in variables:
                    a=ds[var]
                    unit=a.attrs.get('units','').replace(' ','').lower()
                    if var=='VHM0' and unit not in ['m','meter','metre','meters']:raise ValueError('Wave units must be metres')
                    if var!='VHM0' and unit not in ['m/s','ms-1','ms^-1','ms**-1']:raise ValueError('Current units must be m/s')
                    depth=None
                    if 'depth' in a.dims:
                        idx=int(np.argmin(np.abs(ds.depth.values)));depth=float(ds.depth.values[idx]);a=a.isel(depth=idx)
                    a=a.transpose('time','latitude','longitude').sortby(['time','latitude','longitude'])
                    axes=(a.time.values.astype('datetime64[ns]').astype('int64')/1e9,a.latitude.values,a.longitude.values)
                    values=a.values
                    self.fields[var]=Field(axes,values)
                    info['variables'][var]=dict(units=a.attrs.get('units'),depth_m=depth,missing=int((~np.isfinite(values)).sum()),total=values.size,persistent_missing=int(np.all(~np.isfinite(values),axis=0).sum()),min=float(np.nanmin(values)),max=float(np.nanmax(values)))
                self.metadata[key]=info
        self.t0=max(f.axes[0][0] for f in self.fields.values());self.t1=min(f.axes[0][-1] for f in self.fields.values())
        self.lo=np.max([[f.axes[2][0],f.axes[1][0]] for f in self.fields.values()],axis=0)
        self.hi=np.min([[f.axes[2][-1],f.axes[1][-1]] for f in self.fields.values()],axis=0)
        # Optional explicit land mask: land=1, water=0; unknown is rejected.
        if config.get('land_mask'):
            with xr.open_dataset(config['land_mask']) as ds:
                a=ds['land'].transpose('latitude','longitude').sortby(['latitude','longitude'])
                self.land=RegularGridInterpolator((a.latitude.values,a.longitude.values),a.values,method='nearest',bounds_error=False,fill_value=np.nan)
            self.metadata['land_mask']=dict(path=config['land_mask'],sha256=sha256(config['land_mask']))
    def sample(self,points):
        p=np.atleast_2d(points)
        if self.land is not None:
            land=self.land(p[:,1:])
            if np.any(~np.isfinite(land)):raise CoverageError('missing_land_mask')
            if np.any(land>=.5):raise CoverageError('land')
        return np.column_stack([self.fields[k].sample(p) for k in ['VHM0','uo','vo']])
    def at(self,epoch,lonlat):
        ll=np.asarray(lonlat)
        return self.sample(np.column_stack((np.broadcast_to(epoch,ll.shape[:-1]),ll[...,1],ll[...,0])))
    def coverage(self,frame,case,spacing):
        # Validate corners of every CMEMS interpolation cell intersecting corridor bbox
        # for every environmental frame bracketing the complete horizon.
        w=case['corridor_half_width_m'];geo=frame.geo([[0,-w],[0,w],[frame.length,-w],[frame.length,w]])
        lo=geo.min(0);hi=geo.max(0);start=case['epoch'];end=start+case['horizon_s']
        summaries={}
        for name,f in self.fields.items():
            bounds=[(start,end),(lo[1],hi[1]),(lo[0],hi[0])];slices=[]
            for axis,(a,b) in zip(f.axes,bounds):
                if a<axis[0] or b>axis[-1]:raise CoverageError('outside_time' if axis is f.axes[0] else 'outside_domain')
                i=max(0,np.searchsorted(axis,a,side='right')-1);j=min(len(axis),np.searchsorted(axis,b,side='left')+1)
                slices.append(slice(i,j))
            box=f.values[tuple(slices)]
            if not np.isfinite(box).all():raise CoverageError('missing_data_corridor_'+name)
            summaries[name]=dict(shape=list(box.shape),min=float(box.min()),max=float(box.max()))
        if self.land is not None:
            xx,yy=np.meshgrid(np.arange(0,frame.length+spacing,spacing),np.arange(-w,w+spacing,spacing))
            ll=frame.geo(np.column_stack((np.minimum(xx.ravel(),frame.length),yy.ravel().clip(-w,w))))
            v=self.land(ll[:,::-1])
            if not np.isfinite(v).all():raise CoverageError('missing_land_mask')
            if np.any(v>=.5):raise CoverageError('land_corridor')
        return summaries
