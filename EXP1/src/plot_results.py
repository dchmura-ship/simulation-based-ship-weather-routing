import json
from pathlib import Path
import numpy as np
import pandas as pd
import xarray as xr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from audit import FILES

def plot(case_path,out):
    case=json.loads(Path(case_path).read_text()); out=Path(out)
    ais=pd.read_csv(Path(case_path).parent/'selected_ais.csv')
    t=np.datetime64(pd.Timestamp(case['start_utc']).tz_convert(None))
    with xr.open_dataset(FILES['waves']) as w, xr.open_dataset(FILES['currents']) as c:
        wave=w.VHM0.interp(time=t); u=c.uo.isel(depth=0).interp(time=t); v=c.vo.isel(depth=0).interp(time=t)
        fig,axes=plt.subplots(1,3,figsize=(17,6),sharex=True,sharey=True)
        for ax,s in zip(axes,['full','waves','currents']):
            mesh=ax.pcolormesh(w.longitude,w.latitude,wave,cmap='Blues',shading='auto',vmin=0,vmax=3.3)
            ax.set_facecolor('#bdbdbd')
            sl=(slice(None,None,10),slice(None,None,10))
            xx,yy=np.meshgrid(c.longitude,c.latitude)
            q=ax.quiver(xx[sl],yy[sl],u.values[sl],v.values[sl],scale=5,color='#555555',width=.002)
            ax.plot(ais.Longitude,ais.Latitude,'k-',lw=2,label='AIS')
            for path in sorted(out.glob(f'track_{s}_*.csv'))[:3]:
                tr=pd.read_csv(path); ax.plot(tr.lon,tr.lat,'o-',ms=2,lw=1,label='seed '+path.stem.split('_')[-1])
            ax.scatter(*case['start'],marker='s',color='green',zorder=10)
            ax.scatter(*case['target'],marker='*',color='red',s=100,zorder=10)
            ax.set_title(s); ax.set_xlabel('Longitude [E]'); ax.legend(fontsize=8)
            ax.set_aspect(1/np.cos(np.deg2rad(ais.Latitude.mean())))
            ax.set_xlim(max(14.014,ais.Longitude.min()-.6),min(19.985,ais.Longitude.max()+.6))
            ax.set_ylim(max(53.009,ais.Latitude.min()-.4),min(56.99,ais.Latitude.max()+.4))
        axes[0].set_ylabel('Latitude [N]')
        fig.colorbar(mesh,ax=axes,shrink=.7,label='VHM0 [m] at AIS departure')
        axes[-1].quiverkey(q,.8,1.05,.2,'0.2 m/s',coordinates='axes')
        fig.suptitle('AIS and seeds 42-44; gray = missing wave field (not a coastline)')
        fig.savefig(out/'route_comparison.png',dpi=180,bbox_inches='tight'); plt.close(fig)
    rows=json.loads((out/'results.json').read_text())
    duration=case['selected']['duration_s']
    pd.DataFrame([dict(scenario=r['scenario'],seed=r['seed'],ais_duration_s=duration,simulated_elapsed_s=r['F'][1],simulated_transit_s=r['F'][1] if r['feasible'] else np.nan,difference_s=r['F'][1]-duration if r['feasible'] else np.nan,arrived=r['feasible']) for r in rows]).to_csv(out/'transit_comparison.csv',index=False)

if __name__=='__main__':
    import sys
    plot(sys.argv[1],sys.argv[2])
