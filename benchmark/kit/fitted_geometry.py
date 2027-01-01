"""Object-side geometry used by fitted and compliant Panda profiles. Does not edit LIBERO files.
Non-hand pairs, visible geoms, states, action space and task logic are preserved.
The hand now interacts with convex approximations of the visible surfaces.
"""
import xml.etree.ElementTree as ET
from pathlib import Path
import json,numpy as np
import mujoco as mj
from functools import lru_cache
from .touch_grid import NativeGrid,specification,attach
from .registration import verify_files,verify_registration
PROFILE=Path(__file__).with_name('fitted')
def text(x):return ' '.join(format(float(i),'.10g') for i in np.ravel(x))
@lru_cache(maxsize=4)
def profiles(root=PROFILE):
    data={}
    for p in verify_files(root):
        z=json.loads(p.read_text())
        for n in z['names']:
            if n in data:raise ValueError('overlapping recipes '+n)
            data[n]=z
    return data
def inspect_xml(xml):
    el=ET.fromstring(xml)
    if el.find('.//pair') is not None:raise ValueError('Explicit contact pairs need review')
    for g in el.findall('.//default//geom'):
        if g.get('contype','1')!='1' or g.get('conaffinity','1')!='1':raise ValueError('Unrecognized default masks')
    return el
def fitted(xml,recipes=None):
    root=inspect_xml(xml)
    if recipes is None:recipes=profiles()
    asset=root.find('asset');world=root.find('worldbody')
    used={};meshes=set();extra=0;hand_count=0
    for body in [world,*world.iter('body')]:
        n=body.get('name','');hand=n.startswith('gripper0_')
        recipe=recipes.get(n)
        active=[]
        for g in body.findall('geom'):
            t=int(g.get('contype','1'));a=int(g.get('conaffinity','1'))
            if t not in [0,1] or a not in [0,1]:raise ValueError('Unexpected collision mask on '+n)
            if not (t or a):continue
            if hand:
                # Group 2 is a hand, its partners also include group 4.
                g.set('contype',str(2*t));g.set('conaffinity',str(6*a));hand_count+=1
            elif recipe:
                # Keep all ordinary object/object and object/arm interactions in bit 1.
                active.append((g,t,a))
            else:
                g.set('contype',str(5*t));g.set('conaffinity',str(3*a))
        if not (recipe and active):continue
        original,t,a=active[0]
        if {(u,v) for _,u,v in active}!={(t,a)}:raise ValueError('Mixed collision masks for '+n)
        props={k:v for k,v in original.attrib.items() if k in ('condim','friction','solimp','solref','solmix','priority','margin','gap')}
        used[n]=recipe['visual']
        shapes=recipe['shapes']
        if shapes[0]['kind']=='support':
            newheight=shapes[0]['height'];shapes=[]
            for geom,_,_ in active:
                if geom.get('type')!='box':raise ValueError('unrecognized table')
                pos=np.fromstring(geom.get('pos','0 0 0'),sep=' ');sz=np.fromstring(geom.get('size'),sep=' ')
                q=np.fromstring(geom.get('quat','1 0 0 0'),sep=' ');q/=np.linalg.norm(q)
                mat=np.empty(9);mj.mju_quat2Mat(mat,q);half=np.abs(mat[6:])@sz
                if abs(pos[2]+half-newheight)<.020:pos[2]=newheight-half
                shapes.append(dict(kind='box',size=sz,quat=q,pos=pos))
        for i,p in enumerate(shapes):
            ident='padfit_'+recipe['visual'][:14]+'_'+str(i)
            geom=ET.SubElement(body,'geom',name='padfit_'+n+'_'+str(i),type=p['kind'],group='3',rgba='0 0 0 0',mass='0',contype=str(4*t),conaffinity=str(2*a),**props)
            if p['kind']=='mesh':
                if ident not in meshes:
                    ET.SubElement(asset,'mesh',name=ident,vertex=text(p['verts']))
                    meshes.add(ident)
                geom.set('mesh',ident)
            for k in ('size','pos','quat'):
                if k in p:geom.set(k,text(p[k]))
            extra+=1
    # The stock finger mesh rounds off the corner of a rectangular collision pad.
    # Add the actual two box faces as a separate passive skin in this profile.
    # Match geometry exactly, never the magnitude or position of measured forces.
    for side in (1,2):
        parent=world.find('.//body[@name="gripper0_finger_joint%d_tip"]'%side)
        pad=parent.find('geom[@name="gripper0_finger%d_pad_collision"]'%side)
        args={k:pad.attrib[k] for k in ('type','pos','quat','size')}
        ET.SubElement(parent,'geom',name=f'padfit_skin_{side}',mass="0",group="1",contype="0",conaffinity="0",rgba=".095 .135 .193 1",**args)
    if hand_count!=5:raise ValueError('unexpected Panda hand')
    return ET.tostring(root,encoding='unicode'),dict(bodies=used,colliders=extra,meshes=len(meshes))
def assert_unchanged(before,after):
    delta={}
    for k in ['body_mass','body_inertia','body_ipos','body_iquat','body_pos','body_quat','dof_armature','dof_frictionloss',
              'jnt_range','dof_damping','cam_pos','cam_quat','cam_fovy','actuator_gainprm','actuator_ctrlrange','qpos0']:
        a,b=getattr(before,k),getattr(after,k)
        diff=float(np.max(np.abs(a-b),initial=0))
        if diff>1.e-9:raise ValueError((k,diff))
        delta[k]=diff
    for typ,n in [('body',before.nbody),('joint',before.njnt),('actuator',before.nu)]:
        for i in range(n):assert getattr(before,typ)(i).name==getattr(after,typ)(i).name
    assert (before.nq,before.nv,before.nu)==(after.nq,after.nv,after.nu)
    # Original geoms retain the same ordering within each body and the new geoms
    # have zero mass. Collision proxies are invisible. The two pad skins are visible.
    retained=[i for i in range(after.ngeom) if not after.geom(i).name.startswith('padfit_')]
    assert [before.geom(i).name for i in range(before.ngeom)]==[after.geom(j).name for j in retained]
    for k in ['geom_type','geom_size','geom_pos','geom_quat','geom_rgba','geom_friction','geom_group','geom_bodyid']:
        assert np.allclose(getattr(before,k),getattr(after,k)[retained],rtol=0,atol=1.e-8),k
    # Exhaustively verify eligibility for existing pairs using compiled masks.
    t=before.geom_contype;a=before.geom_conaffinity;to=after.geom_contype;ao=after.geom_conaffinity
    idx=np.array(retained);partner=np.array([before.body(i).name.startswith('gripper0_') for i in before.geom_bodyid])
    choices=(to[:,None]&ao[None,:])!=0;choices=choices|choices.T
    old=(t[:,None]&a[None,:])!=0;old=old|old.T
    nonhand=~(partner[None,:]^partner[:,None])
    assert np.array_equal(choices[np.ix_(idx,idx)][nonhand],old[nonhand])
    allnew=np.ones(after.ngeom,dtype=bool);allnew[idx]=False
    skin=np.array([after.geom(i).name.startswith('padfit_skin_') for i in range(after.ngeom)])
    assert skin.sum()==2 and not choices[skin].any()
    for j in (1,2):
        v=after.geom(f'padfit_skin_{j}');c=after.geom(f'gripper0_finger{j}_pad_collision')
        for key in ('size','pos','quat','bodyid'):
            assert np.array_equal(getattr(v,key),getattr(c,key))
    allnew&=~skin
    assert not choices[np.ix_(allnew,allnew)].any()
    assert not choices[np.ix_(allnew,idx[~partner])].any()
    for body in np.unique(after.geom_bodyid[allnew]):
        b=before.geom_bodyid==body;new=(after.geom_bodyid==body)&allnew
        assert not choices[np.ix_(idx[partner],idx[b])].any()
        assert np.array_equal(old[np.ix_(partner,b)].any(1),choices[np.ix_(idx[partner],new)].any(1))
    verify_registration(before,after)
    return max(delta.values())
def attach_fitted(env,resolution=16,lab=False):
    from .grid_build import load
    load();source=env.env.model.get_xml()
    xml,profile=fitted(source)
    before=mj.MjModel.from_xml_string(source)
    env.reset_from_xml_string(specification(env,resolution,source_xml=xml))
    if lab:
        from .lab.camera import tune
        tune(before);tune(env.sim.model._model)
    g=NativeGrid(env.sim.model._model,env.sim.data._data,resolution)
    assert_unchanged(before,g.m)
    return g
