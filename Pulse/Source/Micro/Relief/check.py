from pathlib import Path
import sys,numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'geo'))
import sculpt as sc
dst=Path(sys.argv[1]) if len(sys.argv)>1 else D/'build/GNM.glb'
weights=Path(sys.argv[2]) if len(sys.argv)>2 else D/'Adaptive/Conversion/weights/gnm-v4/v4_0/gnm_openxr_head.npz'
head,blob=sc.read_glb(dst)
mesh=head["meshes"][0]
p=mesh["primitives"][0]
v,g,q,w,f=sc.mesh_info(head,blob,weights)
names=mesh['extras']['targetNames']
assert len(names)==len(set(names))==190
def pos(name):
    a=sc.accessor(head,blob,p["targets"][names.index(name)]["POSITION"])
    result=np.zeros_like(v)
    result[w]=a
    assert np.array_equal(result[w],a)
    return result
sculpt=np.sum([pos(name) for name in names if name.startswith('sculpt_')],0)
local=np.stack([pos('relief'+str(i)) for i in range(24)])
blocked=~g['skin_exterior']
for key in ('eyes','eye_sockets','upper_lip','lower_lip','mouth_sock','teeth','gums','tongue','ears'):
    blocked |= g[key]
assert not local[:,blocked,:].any()
def areas(where):
    a,b,c=where[f].transpose(1,0,2)
    return np.cross(b-a,c-a)
tests=[v,v+pos('fittedMouth9')+.9*(pos('lip_corner_puller_l')+pos('lip_corner_puller_r')),v+.85*(pos('cheek_raiser_l')+pos('cheek_raiser_r'))+.65*(pos('eyes_closed_l')+pos('eyes_closed_r'))]
rng=np.random.default_rng(3)
for pose in tests:
    a=areas(pose)
    den=(a*a).sum(1)
    metrics=[]
    for u in np.vstack([np.ones(24),-np.ones(24),rng.choice([-1.,1.],size=(24,24))]):
        change=(local*u[:,None,None]).sum(0)+1.4*sculpt
        b=areas(pose+change)
        metrics.append(np.min((a*b).sum(1)/np.maximum(1e-15,den)))
    print('minimum signed area ratio',min(metrics))
    assert min(metrics)>0
print('Pass: protected anatomy, welds and combined shape stress on three poses')
