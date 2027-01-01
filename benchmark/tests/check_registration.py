"""Re-bin archived pad-side coordinates and compare complete grids. No dynamics."""
from pathlib import Path
import json
import sys
import numpy as np
from check_readouts import unpack, grid, ROOT

DATA = ROOT / 'reference/setup'


def summarize(v):
    v=np.asarray(v, dtype=np.float64)
    assert np.isfinite(v).all() and np.all(v >= 0)
    q=np.percentile(v,[50,95,100])
    return dict(n=len(v),median_mm=q[0],p95_mm=q[1],max_mm=q[2],
                over_2mm=int((v>2).sum()),over_5mm=int((v>5).sum()))


def compare(pages):
    catalog = json.loads((ROOT/'catalog.json').read_text())
    show={f"task_{r['id']:03d}_demo_00":r['code'] for r in catalog if r['code']}
    show.update(heat_0_00='Heat',lab_321_0='lab')
    with np.load(DATA/'pad-points.npz', allow_pickle=False) as z:
        name=z['record_id'].tolist()
        bounds=z['offsets']
        t,side,uvn,f,gap=[z[k] for k in ('tick','side','pad_face_uvn_m','force_N','other_visible_gap_mm')]
        u,v=np.clip(np.floor(2000*(uvn[:,:2]+.008)),0,31).astype(int).T
        # Row and column are compared separately from left/right assignment.
        np.testing.assert_array_equal(z['cell'],v*32+u)
    assert set(side)=={0,1} and len(name)==267 and len(bounds)==268
    assert len(f)==len(gap)==bounds[-1] and np.isfinite(f).all()
    with np.load(DATA/'force-audit.npz', allow_pickle=False) as z:
        assert name[:265]==z['record_id'].tolist()
        raw,cuts=z['pad_force_N'],z['offsets']
    with np.load(DATA/'solver-check.npz', allow_pickle=False) as z:
        err=z['max_delta_by_record']
        assert err.shape==(265,6) and np.max(err[:,:3]) < 1e-9
    max_pad,max_grid=0.,0.
    frame_count=0
    for j,key in enumerate(name):
        sl=slice(bounds[j],bounds[j+1])
        if j<265:
            expected=raw[cuts[j]:cuts[j+1]]
        else:
            with np.load(DATA/(show[key]+'.npz'), allow_pickle=False) as ext:
                expected=ext['pad_force_N']
        totals=np.zeros(expected.shape,dtype=np.float64)
        np.add.at(totals,(t[sl],side[sl]),f[sl])
        max_pad=max(max_pad,float(abs(expected-totals).max(initial=0)))
        if pages and key in show:
            obj=unpack(pages/'data/readouts'/(show[key]+'.js'))
            active=(t[sl]%5)==0
            indices=tuple(x[active] for x in (t[sl]//5, side[sl],v[sl]*32+u[sl]))
            displayed=grid(obj)
            pred=np.zeros(displayed.shape,dtype=np.float64)
            np.add.at(pred,indices,f[sl][active])
            max_grid=max(max_grid,float(abs(pred-displayed).max(initial=0)))
            # Check the side and location of every resolved active cell.
            np.testing.assert_array_equal(np.linalg.norm(pred,axis=-1) > 1e-4,
                                          np.linalg.norm(displayed,axis=-1) > 1e-4)
            frame_count+=len(pred)
    assert max_pad < 1e-4 and max_grid < 1e-4
    external=gap[:bounds[265]]
    stock_gap=summarize(external[external>=0])
    assert stock_gap['n']==287309
    result=dict(panda_pad_points=len(f),stock_external=stock_gap,
                max_abs_pad_error_N=max_pad,archived_engine_force_check_N=float(err[:,:3].max()))
    if pages:
        result.update(panda_grid_frames=frame_count,max_abs_cell_error_N=max_grid)
    insertion=[]
    for code in ('20100','20101','20102'):
        with np.load(DATA/(code+'.npz'),allow_pickle=False) as z:
            raw=z['tile_force_N']
            rebuilt=np.zeros_like(raw,dtype=float)
            idx=tuple(z[k] for k in ['tick','side','row','col'])
            np.add.at(rebuilt,idx,z['force_N'])
            difference=float(np.abs(rebuilt-raw).max())
            assert difference < 1e-4
            mag=np.linalg.norm(raw.astype(float).sum(axis=(2,3)),axis=-1)
            insertion.append(dict(code=code,frames=len(mag),points=len(z['tick']),
               initial_N=mag[0].tolist(),max_step_change_N=float(abs(np.diff(mag,axis=0)).max()),
               max_abs_cell_error_N=difference,max_cell_excess_mm=float(z['cell_excess_m'].max()*1000),
               other_visible_gap=summarize(z['other_visible_gap_mm'])))
            if pages:
                tile=grid(unpack(pages/'data/readouts'/(code+'.js'))).reshape(raw.shape)
                np.testing.assert_allclose(tile,rebuilt,atol=1e-4,rtol=0.)
    result['insertion']=insertion
    return result


if __name__=='__main__':
    if not __debug__:
        sys.exit('Run without -O')
    pages=Path(sys.argv[1]) if len(sys.argv)>1 else None
    print(json.dumps(compare(pages),indent=2))
