import json
import hashlib
import os
from pathlib import Path
import numpy as np

def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def write_json(path, value):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    def convert(v):
        if isinstance(v,np.ndarray): return v.tolist()
        if isinstance(v,np.generic): return v.item()
        if isinstance(v,Path): return str(v)
        raise TypeError(type(v).__name__)
    tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_text(json.dumps(value,indent=2,ensure_ascii=False,default=convert,allow_nan=False),encoding='utf-8')
    os.replace(tmp,p)

def sha256(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
    return h.hexdigest()

def fingerprint(config):
    return hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest()

def load_config(path):
    c=read_json(path)
    for k in ['waves','currents','ais_dir','land_mask']:
        if c.get(k) and not Path(c[k]).is_absolute():c[k]=str((Path(path).resolve().parent/c[k]).resolve())
    assert c['simulation']['dt_s']>0
    assert c['simulation']['verification_dt_s']<c['simulation']['dt_s']
    assert c['model']['min_speed_m_s']>0
    assert c['model']['max_speed_m_s']>c['model']['min_speed_m_s']
    assert c['selection']['min_cases']>=3
    assert np.isclose(sum(c['analysis']['weights']),1)
    for mode in ['pilot','full']:
        n=c['optimization'][mode+'_population'];b=c['optimization'][mode+'_budget']
        if b<n or b%n:raise ValueError('Simulator budget must be a positive multiple of population size')
    return c

class Frame:
    """Local metric tangent plane, x aligned start->goal; lon/lat always lon first."""
    def __init__(self,start,target):
        self.origin=np.array(start,float)
        self.scale=np.array([6371000*np.pi/180*np.cos(np.deg2rad((start[1]+target[1])/2)),6371000*np.pi/180])
        d=(np.array(target)-self.origin)*self.scale
        self.length=float(np.linalg.norm(d))
        if self.length<=0:raise ValueError('Distinct start and target required')
        self.e=d/self.length;self.n=np.array([-self.e[1],self.e[0]])
        self.basis=np.column_stack((self.e,self.n))
    def local(self,lonlat):return ((np.asarray(lonlat)-self.origin)*self.scale)@self.basis
    def geo(self,xy):return (np.asarray(xy)@self.basis.T)/self.scale+self.origin
    def vector_local(self,east_north):return np.asarray(east_north)@self.basis

def angle_diff(a,b):return (a-b+np.pi)%(2*np.pi)-np.pi

def arrival_fraction(a,b,goal,radius):
    o=np.asarray(a)-goal;v=np.asarray(b)-a;c=float(o@o-radius*radius)
    if c<=0:return 0.
    aa=float(v@v)
    if aa==0:return None
    bb=2*float(o@v);disc=bb*bb-4*aa*c
    if disc<0:return None
    q=(-bb-np.sqrt(disc))/(2*aa)
    return float(q) if 0<=q<=1 else None
