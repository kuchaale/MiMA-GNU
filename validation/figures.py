"""MiMA validation figures. Called by validate.py."""
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import MaxNLocator,NullLocator
import numpy as np
from mpl_toolkits.basemap import Basemap

ink='#132F40'
muted='#465F6C'
teal='#00786C'
orange='#B84A24'
blue='#1A6195'
grid='#D8E1E4'
mpl.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Lato','DejaVu Sans'],'font.size':11,
 'axes.labelcolor':ink,'text.color':ink,'xtick.color':muted,'ytick.color':muted,'axes.edgecolor':grid,
 'xtick.major.size':0,'ytick.major.size':0,'pdf.fonttype':42,'axes.titleweight':'bold',
 'axes.titlelocation':'left','axes.titlepad':9,'axes.spines.top':False,'axes.spines.right':False,
 'axes.spines.left':False,'axes.spines.bottom':False,'figure.facecolor':'white','savefig.facecolor':'white'})
def ramp(name,colors):
    return LinearSegmentedColormap.from_list(name,colors)
thermal=ramp('thermal',['#332B6B','#375596','#3889BB','#79CBD0','#F3EFCB','#F9BC62','#DB6337','#942735'])
wet=ramp('wet',['#FAF4DA','#C3E4CD','#64CAB8','#209D9A','#146997','#253F83','#472064'])
wind=ramp('winds',['#423176','#405E9F','#7EBFCD','#F4F4ED','#F7BF7C','#DC6637','#8F2236'])
ticklat=np.arange(-90,91,30)
def latitude(x):
    return str(abs(int(x)))+'°'+('N' if x>0 else 'S' if x<0 else '')
def txt(fig,x,y,s,sz=11,c=ink,bold=False,align='left',**kwargs):
    fig.text(x,y,s,fontsize=sz,color=c,fontweight='bold' if bold else 'normal',ha=align,va='center',**kwargs)
def page(i,chapter,title,subtitle):
    fig=plt.figure(figsize=(12,8.5))
    txt(fig,.065,.952,'MiMA    /    YEAR 1     •     '+chapter.upper(),10,teal,True)
    txt(fig,.935,.952,f'{i:02}   /   06',10,muted,True,'right')
    txt(fig,.065,.888,title,25,ink,True)
    txt(fig,.065,.837,subtitle,12,muted)
    fig.add_artist(plt.Line2D([.065,.935],[.065,.065],transform=fig.transFigure,lw=.8,c=grid))
    txt(fig,.065,.036,'MiMA   /   GNU Fortran 9.3    •    4 MPI ranks    •    T42, 40 levels    •    RRTM',9.5,muted)
    txt(fig,.935,.036,'360 days   /   62,208 steps',9.5,muted,False,'right')
    return fig
def save(pdf,fig,name):
    pdf.savefig(fig)
    fig.savefig(name,dpi=180)
    plt.close(fig)
def colorbar(fig,m,rect,ticks=None,extend='neither'):
    c=fig.colorbar(m,cax=fig.add_axes(rect),orientation='vertical',ticks=ticks,**({} if hasattr(m,'extend') else {'extend':extend}))
    c.outline.set_visible(False)
    c.ax.tick_params(labelsize=10,pad=6)
def lat_y(ax,extremes=False):
    a=ticklat if extremes else ticklat[1:-1]
    ax.set_yticks(a)
    ax.set_yticklabels([latitude(x) for x in a])
    ax.set_ylim(-90,90)
    ax.tick_params(pad=7,labelsize=10)
def draw(out,days,temp,precip,pressure,water,lat,lon,le,levels,surface,rain,annual_t,annual_u,annual_q,report):
  with PdfPages(out/'MiMA-validation.pdf',metadata={'Title':'MiMA | First-year validation','Subject':'GNU Fortran, 360-day simulation'}) as pdf:
    m=report['metrics']
    fig=page(1,'Global means','How the atmosphere adjusted over 360 days',
             'The atmosphere started at 264 K with 0.002 g/kg of specific humidity. All 360 days contribute to the means.')
    txt(fig,.935,.777,'YEAR MEAN',9,muted,True,'right')
    rows=[('Surface temperature','K',temp,orange,2),('Precipitation','mm/day',precip,blue,2),
          ('Column water vapor','mm',water,teal,2),('Surface pressure','Pa',pressure,'#755095',3)]
    for i,(label,unit,y,col,dec) in enumerate(rows):
        bottom=.634-.157*i
        ax=fig.add_axes([.249,bottom,.533,.121])
        txt(fig,.065,bottom+.078,label,12,ink,True)
        txt(fig,.065,bottom+.043,unit if i<3 else 'Change from day 1, mPa',10.5,muted)
        txt(fig,.935,bottom+.074,f'{y.mean():,.{dec}f}',16,col,True,'right')
        txt(fig,.935,bottom+.036,unit,10,muted,False,'right')
        v=(y-y[0])*1000 if i==3 else y
        ax.set_xlim(0,360)
        ax.set_xticks(np.arange(0,361,60))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=3,min_n_ticks=2))
        ax.ticklabel_format(axis='y',style='plain',useOffset=False)
        ax.grid(axis='both',color=grid,linewidth=.7)
        ax.set_axisbelow(True)
        ax.tick_params(labelsize=9.5,pad=5)
        ax.plot(days if i>=2 else days-.5,v,color=col,lw=1.35 if i<3 else .85)
        if i<3: ax.set_xticklabels([])
        if i in (1,2):ax.set_ylim(bottom=0)
        if i==3:ax.set_xlabel('Elapsed model days',labelpad=5,fontsize=10)
        ax.margins(y=.10)
    txt(fig,.065,.091,'Temperature and precipitation are daily means. Vapor and pressure use daily snapshots. The pressure axis magnifies millipascal changes.',10,muted)
    save(pdf,fig,out/'01-global.png')

    fig=page(2,'Geography','Surface temperature and precipitation',
             'Annual means on the native 128 × 64 grid. Coastlines give geographic context to the model’s smoothed terrain.')
    for j,(z,title,cm,low,high,ticks) in enumerate([
        (surface.mean(0),'Surface temperature  /  K',thermal,220,310,np.arange(220,311,15)),
        (rain.mean(0),'Precipitation  /  mm per day',wet,0,12,np.arange(0,13,2))]):
        y=.489-.36*j
        ax=fig.add_axes([.134,y,.677,.263])
        ax.set_title(title,fontsize=13)
        bm=Basemap(projection='cyl',resolution='c',lon_0=0,fix_aspect=False,ax=ax)
        dx=lon[1]-lon[0]
        zz=np.roll(z,len(lon)//2,axis=1)
        zz=np.column_stack([zz,zz[:,0]])
        edges=np.arange(zz.shape[1]+1)*dx-180-dx/2
        q=ax.pcolormesh(edges,le,zz,cmap=cm,vmin=low,vmax=high,rasterized=True,shading='flat')
        bm.drawcoastlines(linewidth=.39,color='#263D49',zorder=3)
        ax.set_xlim(-180,180)
        ax.set_xticks(np.arange(-180,181,60))
        ax.set_xticklabels(['180°','120°W','60°W','0°','60°E','120°E','180°'])
        lat_y(ax)
        ax.axhline(0,color=ink,lw=.5,alpha=.42,ls='--')
        ext='both' if z.min()<low and z.max()>high else 'max' if z.max()>high else 'min' if z.min()<low else 'neither'
        colorbar(fig,q,[.839,y,.014,.263],ticks,ext)
        ax.text(1,1.055,f'Grid range   {z.min():.1f} – {z.max():.1f}',transform=ax.transAxes,ha='right',fontsize=10,color=muted)
    txt(fig,.065,.085,'Coastlines from GSHHG via Basemap. Colors show grid-cell values without spatial smoothing.',9.5,muted)
    save(pdf,fig,out/'02-surface.png')

    fig=page(3,'Latitude and time','Where the seasonal changes occurred',
             'Each column shows one day. Averaging along each latitude circle reveals changes shared across longitudes.')
    surfz=surface.mean(-1)
    rainz=rain.mean(-1)
    anom=surfz-surfz.mean(0)
    for j,(z,title,cm,low,high,ticks) in enumerate([
        (anom,'Surface temperature relative to each latitude’s annual mean  /  K',wind,-20,20,[-20,-10,0,10,20]),
        (rainz,'Zonal mean precipitation  /  mm per day',wet,0,10,np.arange(0,11,2))]):
        y=.491-.355*j
        ax=fig.add_axes([.134,y,.677,.263])
        ax.set_title(title,fontsize=13)
        q=ax.pcolormesh(np.arange(361),le,z.T,cmap=cm,vmin=low,vmax=high,rasterized=True,shading='flat')
        ax.set_xticks(np.arange(0,361,30))
        lat_y(ax)
        if j:ax.set_xlabel('Elapsed model days',fontsize=10)
        ax.axhline(0,color=ink,lw=.65,ls='--',alpha=.6)
        colorbar(fig,q,[.839,y,.014,.263],ticks,'both' if j==0 else 'max')
    save(pdf,fig,out/'03-season.png')

    fig=page(4,'Vertical structure','Temperature and winds by height',
             'MiMA averaged these fields over the entire run. The vertical axis uses nominal model pressures on a logarithmic scale.')
    for j,(z,title,cm,lo,hi,ticks) in enumerate([
        (annual_t,'Zonal mean air temperature  /  K',thermal,180,300,np.arange(180,301,20)),
        (annual_u,'Zonal mean wind  /  m per second',wind,-60,60,np.arange(-60,61,20))]):
        y=.494-.35*j
        ax=fig.add_axes([.134,y,.677,.262])
        ax.set_title(title,fontsize=13)
        q=ax.contourf(lat,levels,z,levels=np.linspace(lo,hi,49),cmap=cm,extend='both')
        if hasattr(q, "set_rasterized"): q.set_rasterized(True)
        else:
            for band in q.collections: band.set_rasterized(True)
        if j and z.min()<0<z.max(): ax.contour(lat,levels,z,levels=[0],colors=ink,linewidths=.65)
        ax.set_yscale('log')
        ax.set_ylim(levels[-1],levels[0])
        ax.set_yticks([.2,1,5,20,100,300,950])
        ax.set_yticklabels(['0.2','1','5','20','100','300','950'])
        ax.yaxis.set_minor_locator(NullLocator())
        ax.set_ylabel('Nominal hPa',fontsize=10)
        ax.set_xticks(ticklat[1:-1])
        ax.set_xticklabels([latitude(x) for x in ticklat[1:-1]])
        ax.tick_params(pad=6,labelsize=10)
        ax.set_xlim(lat.min(),lat.max())
        colorbar(fig,q,[.839,y,.014,.262],ticks)
    txt(fig,.065,.088,'Positive wind is eastward. The black contour marks zero wind. Actual pressure varies with surface pressure along each model level.',10,muted)
    save(pdf,fig,out/'04-atmosphere.png')

    checks=report['checks']
    passed=sum(checks.values())
    figs=report['field_statistics']
    invalid=sum(v['invalid'] for v in figs.values())
    count=sum(v['samples'] for v in figs.values())
    outside=sum(v['outside_declared_range'] for v in figs.values())
    fig=page(5,'Extremes','Where the largest excursions occurred',
       'Each row identifies one grid cell. Pressure levels are approximate. Surface fields use daily averages or daily extremes.')
    cols=[.065,.375,.478,.56,.675,.813]
    for x,label in zip(cols,['FIELD','VALUE','DAY','LATITUDE','LONGITUDE','LEVEL']):
        txt(fig,x,.755,label,9.5,teal,True)
    rows=[('dext/t_surf_min','min','Lowest surface temperature','K'),
          ('dext/t_surf_max','max','Highest surface temperature','K'),
          ('davg/precip','max','Highest daily precipitation','mm/day'),
          ('daily/temp','min','Lowest air temperature','K'),
          ('daily/temp','max','Highest air temperature','K'),
          ('daily/ucomp','min','Strongest westward wind','m/s'),
          ('daily/ucomp','max','Strongest eastward wind','m/s'),
          ('daily/sphum','max','Highest specific humidity','g/kg')]
    for i,(name,op,label,unit) in enumerate(rows):
        value=figs[name][op]*{'mm/day':86400,'g/kg':1000}.get(unit,1)
        point=figs[name][op+'_at']
        la=point['latitude']
        lo=point['longitude_east']
        if lo>180:lo-=360
        level=f"{point['nominal_hPa']:.2f} hPa" if 'nominal_hPa' in point else 'Surface'
        row=[label,f'{value:.1f} {unit}',str(point['day']),f"{abs(la):.1f}°"+('N' if la>0 else 'S'),
             f"{abs(lo):.1f}°"+('E' if lo>0 else 'W' if lo<0 else ''),level]
        y=.701-i*.063
        for n,(x,entry) in enumerate(zip(cols,row)):
            txt(fig,x,y,entry,10.8,ink,n==0)
        fig.add_artist(plt.Line2D([.065,.935],[y-.031,y-.031],transform=fig.transFigure,lw=.6,c=grid))
    txt(fig,.065,.178,'Wind and air temperature use one snapshot per day, so faster extremes may be missed. Negative zonal winds flow westward.',11)
    txt(fig,.065,.142,'The surface temperature extremes include all timesteps. The precipitation maximum uses a whole day’s mean rate.',11)
    txt(fig,.065,.106,'Ties show the first occurrence. Locations identify model grid points and do not represent station observations.',11)
    save(pdf,fig,out/'05-extremes.png')

    fig=page(6,'Validation record',f'{passed} of {len(checks)} numerical and file checks passed',
         'These checks assess internal consistency. They cannot establish agreement with an Intel build or observations.')
    def result(y,label,value):
        txt(fig,.065,y,label,11.5,ink,True)
        txt(fig,.337,y,value,11.2,ink)
        fig.add_artist(plt.Line2D([.065,.935],[y-.026,y-.026],transform=fig.transFigure,lw=.6,c=grid))
    def status(phrase):
        subset=[v for k,v in checks.items() if phrase in k]
        return 'Passed' if subset and all(subset) else 'Review'
    result(.76,'Daily time axes',status('time axis')+'   /   360 snapshots, 360 daily means, 360 daily extremes and one year mean')
    result(.702,'Merged fields',status('match all ranks')+'   /   Compared with all four rank files for each of the four output groups')
    result(.644,'Missing or non-finite values',f'{invalid:,} of {count:,} field values     •     {outside:,} outside declared NetCDF ranges')
    result(.586,'Daily extremes',status('daily extremes')+' for temperature bounds     •     '+status('at maximum')+' for the precipitation maximum')
    result(.528,'Global pressure',f'{np.ptp(pressure):.6f} Pa peak to peak     •     {pressure[-1]-pressure[0]:+.6f} Pa from first to last snapshot')
    result(.470,'Restart files',status('restart readable')+' for six NetCDF files     •     '+status('start of year 2')+' for the end date')
    if 'budget_residual_mm' in m:
        result(.412,'Water budget',f"Vapor increased {m['vapor_increase_mm']:.2f} mm. Logged evaporation minus precipitation was {m['log_evap_minus_precip_mm']:.2f} mm (±0.36 from rounding).")
    txt(fig,.065,.352,'How to read the first year',15,ink,True)
    txt(fig,.065,.307,f'Surface temperature averaged {temp[:30].mean():.2f} K in the first 30 days and {temp[-30:].mean():.2f} K in the last 30 days. Both seasonal variation and',11)
    txt(fig,.065,.280,'adjustment from the initial conditions can affect this difference. A single year cannot establish climate equilibrium.',11)
    txt(fig,.065,.226,'Global means use Gaussian latitude weights. Column vapor sums specific humidity times layer pressure thickness',11)
    txt(fig,.065,.199,'divided by model gravity (9.80 m/s²). The model applies a mass correction, so small pressure changes are expected.',11)
    txt(fig,.065,.145,'The restart check reads file headers and the model clock. It does not test a resumed simulation. Detailed measurements',11)
    txt(fig,.065,.118,'and checksums are in checks.json. Daily global means are in daily.csv.',11)
    save(pdf,fig,out/'06-checks.png')
