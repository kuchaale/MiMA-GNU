"""Reproduce the 360-day checks and scientific figures from a completed MiMA run.
Usage: python3 validation/validate.py MiMA/run-full.XXXXXX
Needs numpy, netCDF4, matplotlib and basemap. Uses local data only.
"""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
import numpy as np
from netCDF4 import Dataset, default_fillvals

out = Path(__file__).resolve().parents[1] / "results" / Path(sys.argv[1]).resolve().name
out.mkdir(parents=True, exist_ok=True)
run = Path(sys.argv[1]).resolve()
days = np.arange(1,361)
checks, stats, fingerprints = {}, {}, {}
series = {}
fields = dict(daily=['ps','ucomp','temp','sphum'], davg=['t_surf','precip'],
              dext=['t_surf_min','t_surf_max','precip_max'], avg=['temp','ucomp','sphum'])
def check(name, condition):
    checks[name] = bool(condition)
    if not condition:
        print('REVIEW',name)

def checksum(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(2**20), b''): h.update(chunk)
    fingerprints[str(path.relative_to(run))] = h.hexdigest()

def inspect(v, a, key, start):
    # Inspect unmasked values so invalid and fill values cannot silently disappear.
    item = stats.setdefault(key,dict(samples=0,invalid=0,outside_declared_range=0,units=v.units))
    ok = np.isfinite(a)
    for value in (default_fillvals[v.dtype.str[1:]], getattr(v,'_FillValue',None),getattr(v,'missing_value',None)):
        if value is not None: ok &= a!=value
    item['samples'] += int(a.size)
    item['invalid'] += int((~ok).sum())
    if hasattr(v,'valid_range'):
        lo,hi=v.valid_range
        item['outside_declared_range'] += int(((a<lo)|(a>hi)).sum())
    if ok.any():
        for name,reduce,compare in [('min',np.argmin, np.less),('max',np.argmax, np.greater)]:
            if not ok.all():
                a=np.where(ok,a,np.inf if name=='min' else -np.inf)
            loc=np.unravel_index(reduce(a),a.shape)
            value=float(a[loc])
            if name in item and not compare(value,item[name]):
                continue
            item[name]=value
            record={'latitude':float(lat[loc[-2]]),'longitude_east':float(lon[loc[-1]])}
            if not key.startswith('avg/'): record['day']=int(start+loc[0]+1)
            if a.ndim==4: record['nominal_hPa']=float(levels[loc[1]])
            item[name+'_at']=record

def require_grid(d,group):
    global lat,lon,le,weights,levels,db
    if group=='daily':
        lat,lon,le,levels=[d[k][:].astype(float) for k in ('lat','lon','latb','pfull')]
        nodes, weights=np.polynomial.legendre.leggauss(64)
        db=np.diff(d['bk'][:].astype(float))
        check('T42 Gaussian latitudes and regular longitudes',np.allclose(np.sin(np.deg2rad(lat)),nodes,atol=2e-7)
              and np.allclose(lon,np.arange(128)*360/128))
        check('40 ordered sigma layers',np.all(np.diff(levels)>0) and len(levels)==40 and np.all(db>0)
              and np.isclose(db.sum(),1) and np.all(d['pk'][:]==0))
        check('Cell bounds agree with Gaussian weights',np.allclose(np.diff(np.sin(np.deg2rad(le))),weights,atol=2e-7))
    check(group+' grid matches', np.array_equal(d['lat'][:],lat) and np.array_equal(d['lon'][:],lon)
          and ('pfull' not in d.variables or np.array_equal(d['pfull'][:],levels)))
    check(group+' calendar',d['time'].calendar in ('360','360_day') and d['time'].units.startswith('days since 0001-01-01'))
    t=d['time'][:]
    target={'daily':days, 'avg':np.array([180.])}.get(group,days-.5)
    check(group+' time axis',np.array_equal(t,target))
    if group!='daily':
        bounds=np.array([[0,360]]) if group=='avg' else np.column_stack([days-1,days])
        check(group+' complete contiguous intervals',np.array_equal(d['time_bounds'][:],bounds)
              and np.array_equal(d['average_T1'][:],bounds[:,0]) and np.array_equal(d['average_T2'][:],bounds[:,1])
              and np.array_equal(d['average_DT'][:],bounds[:,1]-bounds[:,0]))

def global_mean(x):
    return np.average(x.mean(axis=-1,dtype=float),axis=-1,weights=weights)

def process(group):
    path=run/('atmos_'+group+'.nc')
    checksum(path)
    with Dataset(path) as d:
        d.set_auto_mask(False)
        require_grid(d,group)
        # Compare each merged latitude slice to the original rank output.
        tiles=sorted(run.glob(path.name+'.[0-9][0-9][0-9][0-9]'))
        parts=[Dataset(f) for f in tiles]
        coverage=np.zeros(64,int)
        for part in parts:
            part.set_auto_mask(False)
            s,e=part['lat'].domain_decomposition[-2:]
            coverage[s-1:e]+=1
        check(group+' four complete MPI partitions',len(parts)==4 and (coverage==1).all())
        matches=True
        for key in fields[group]:
            v=d[key]
            label=group+'/'+key
            t=len(d['time'])
            check(label+' shape',v.shape==((t,40,64,128) if v.ndim==4 else (t,64,128)))
            series[label]=[]
            for i in range(0,t,12):
                block=slice(i,i+12)
                a=v[block]
                inspect(v,a,label,i)
                for part in parts:
                    s,e=part['lat'].domain_decomposition[-2:]
                    if not np.array_equal(a[...,s-1:e,:],part[key][block]): matches=False
                if group=='daily' and key=='sphum':
                    # Layer pressure thickness is ps * delta sigma for the supplied pure sigma grid.
                    water=(a*db[None,:,None,None]).sum(axis=1)*d['ps'][block]/9.80
                    series[label].append(global_mean(water))
                elif group=='daily' and key!='ps':
                    series[label].append(np.average(global_mean(a),axis=1,weights=db))
                else: series[label].append(a.astype(float))
            series[label]=np.concatenate(series[label])
        check(group+' merged values match all ranks',matches and len(parts)>0)
        for part in parts:part.close()

for group in fields:process(group)
check('No missing or non-finite fields',all(x['invalid']==0 for x in stats.values()))
check('Within declared NetCDF ranges',all(x['outside_declared_range']==0 for x in stats.values()))
check('Positive pressure',stats['daily/ps']['min']>0)
check('Specific humidity between zero and one',all(0<=stats[k]['min']<=stats[k]['max']<=1 for k in ['daily/sphum','avg/sphum']))
check('Nonnegative precipitation',stats['davg/precip']['min']>=0)
surface=series['davg/t_surf']
rain=series['davg/precip']*86400
check('Temperature mean within daily extremes',np.all(surface>=series['dext/t_surf_min']) and np.all(surface<=series['dext/t_surf_max']))
check('Precipitation mean below or at maximum', np.all(series['davg/precip']<=series['dext/precip_max']))
check('Declared precipitation units',stats['davg/precip']['units']=='kg/m2/s')
pressure=global_mean(series['daily/ps'])
temp=global_mean(surface)
precip=global_mean(rain)
water=series['daily/sphum']
annual_u=series['avg/ucomp'][0].mean(axis=-1)
annual_t=series['avg/temp'][0].mean(axis=-1)
annual_q=series['avg/sphum'][0].mean(axis=-1)
log=(run/'model.log').read_text(errors='replace')
check('No fatal error reported',not re.search(r'FATAL|MPI_ABORT|SIGSEGV|floating.point exception',log,re.I))
check('360 daily progress entries',log.count('Integration completed through')==360)
restart=run/'RESTART'
clock=(restart/'coupler.res').read_text().splitlines()
check('Restart at start of year 2',list(map(int,clock[-1].split()[:6]))==[2,1,1,0,0,0])
restart_names=['atmos_coupled','atmosphere','physics_driver','simple_surface','spectral_dynamics','spectral_physics']
for name in restart_names:
    with Dataset(restart/(name+'.res.nc')) as d:
        check(name+' restart readable',len(d.variables)>0)
for name in ['input.nml','diag_table','field_table','model.log','RESTART/coupler.res']:checksum(run/name)
totals=re.findall(r'^\s*8640\.00\s+([0-9.]+)\s+([0-9.]+)',log,re.M)
metrics=dict(surface_temperature_K=float(temp.mean()),precip_mm_day=float(precip.mean()),
             water_mm=float(water.mean()),mean_ps_Pa=float(pressure.mean()),pressure_span_Pa=float(np.ptp(pressure)),
             pressure_end_minus_first_Pa=float(pressure[-1]-pressure[0]),first30_K=float(temp[:30].mean()),
             last30_K=float(temp[-30:].mean()), water_day1_mm=float(water[0]), water_day360_mm=float(water[-1]))
if totals:
    metrics['log_precip_mm_day'],metrics['log_evap_mm_day']=map(float,totals[-1])
    metrics['netcdf_minus_log_precip_mm_day']=float(precip.mean()-metrics['log_precip_mm_day'])
    # MiMA prints both rates to 0.001 mm/day. The worst-case rounding
    # uncertainty on their annual difference is 360 * (0.0005 + 0.0005) mm.
    q0=float(re.search(r'initial_sphum\s*=\s*([^,\s]+)',(run/'input.nml').read_text(),re.I).group(1))
    p0=float(re.search(r'mean surface pressure=\s*([0-9.]+) mb',log).group(1))*100
    metrics['initial_water_mm']=q0*p0/9.80
    metrics['vapor_increase_mm']=float(water[-1]-metrics['initial_water_mm'])
    metrics['log_evap_minus_precip_mm']=360*(metrics['log_evap_mm_day']-metrics['log_precip_mm_day'])
    metrics['budget_residual_mm']=metrics['vapor_increase_mm']-metrics['log_evap_minus_precip_mm']
    check('NetCDF precipitation matches rounded model log',abs(metrics['netcdf_minus_log_precip_mm_day'])<=.0005)
    check('Vapor increase consistent with rounded evaporation minus precipitation',abs(metrics['budget_residual_mm'])<=.36)
runtime=re.search(r'Total runtime\s+([0-9.]+)',log)
if runtime:metrics['runtime_seconds']=float(runtime.group(1))
with (out/'daily.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['day','t_surf_mean_K','precip_mean_mm_day','ps_snapshot_Pa','column_vapor_snapshot_mm',
                'sigma_weighted_air_T_snapshot_K','sigma_weighted_zonal_wind_snapshot_m_s'])
    w.writerows(zip(days,temp,precip,pressure,water,series['daily/temp'],series['daily/ucomp']))
report=dict(metrics=metrics,checks=checks,field_statistics=stats,sha256=fingerprints)
(out/'checks.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
print(json.dumps(metrics,indent=2))
print(sum(checks.values()),'of',len(checks),'checks passed')
from figures import draw
draw(out,days,temp,precip,pressure,water,lat,lon,le,levels,surface,rain,annual_t,annual_u,annual_q,report)
