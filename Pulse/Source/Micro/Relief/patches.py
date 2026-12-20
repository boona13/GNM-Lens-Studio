"""Add a spatially band-limited normal displacement basis to a generic GNM v4 mesh."""
from pathlib import Path
import os, sys, json
import numpy as np
D = Path(__file__).resolve().parent
sys.path.insert(0,str(D/'geo'))
import sculpt as sc
S = Path(sys.argv[1]) if len(sys.argv)>1 else D/'Adaptive'
src = D/'geo/built'
dst = D/'local'
dst.mkdir(exist_ok=True)
w = S/'Conversion/weights'
idx = np.array(json.loads((w/'glr-v4/v4_0/tflite/glr_head_small/metadata.json').read_text())['signatures'][0]['tasks'][0]['landmarks']['landmark_indices'])
head,blob = sc.read_glb(src/'GNM.glb')
model = head['meshes'][0]
prim = model['primitives'][0]
v,g,q,weld,f = sc.mesh_info(head,blob,w/'gnm-v4/v4_0/gnm_openxr_head.npz')
n = sc.normals(v,f)
x,y,z = v.T
a = abs(x)
s = sc.smoothstep
# Reserve a small part of the constant upper end of V. The neck fade
# saturates at .48. V is folded about .50, so OpenGL flips are harmless.
attr = head['accessors'][prim['attributes']['TEXCOORD_0']]
uv = np.frombuffer(blob, '<f4', count=2*len(weld), offset=head['bufferViews'][attr['bufferView']]['byteOffset']).reshape(-1,2)
mouth = np.sqrt((x/3.76)**2+((y+7.05)/1.96)**2)
eyes = np.sqrt(((a-3.16)/1.79)**2+((y+.21)/.84)**2)
nose = np.sqrt(((a-1.06)/.74)**2+((y+4.17)/.51)**2)
guard = np.maximum.reduce([1-s(.73,1.14,mouth),.98*(1-s(.56,1.22,eyes)),.85*(1-s(.47,1.22,nose))])
guard *= s(-1.9,.18,z)
mask = (uv[:,1]>.4799) & g['skin_exterior'][weld]
uv[mask,1]=.48+.0197*guard[weld[mask]]
attr['max'][1]=float(uv[:,1].max())
print('Shield',np.count_nonzero(uv[:,1]>.481))
del uv
# Exclude mouth, eye and ear anatomy and every triangle touching them.
blocked=~g['skin_exterior']
for key in ('eyes','eye_sockets','upper_lip','lower_lip','mouth_sock','teeth','gums','tongue','ears'):
    blocked |= g[key]
safe=~blocked
safe[f[blocked[f].any(1)].ravel()]=False
i,j=q.ravel(),np.roll(q,-1,axis=1).ravel()
i,j=np.r_[i,j],np.r_[j,i]
cnt=np.maximum(1,np.bincount(i,minlength=len(v)))
fade=safe.astype(float)
for _ in range(4):
    fade=.22*fade+.78*np.bincount(i,weights=fade[j],minlength=len(v))/cnt
fade*=safe*s(-4,-1.25,z)*s(-.06,.54,n[:,2])*(1-.92*guard)
# Tight saddle and short edges at the alar rim. Protect it even when
# expressions and an inward correction both move the same triangle.
alar=np.sqrt(((a-1.28)/1.30)**2+((y+4.27)/.88)**2)
fade*=.25+.75*s(.47,1.13,alar)
centers=[(0,1.28,.96,1.24),(0,-1.32,.81,1.11),(0,-3.22,.85,.84),(0,-10.57,1.55,1.30)]
for sign in (-1,1):
    centers.extend((sign*u,y0,sx,sy) for u,y0,sx,sy in [
       (2.8,3.96,1.99,1.65),(3.35,1.38,1.38,.83),(5.70,.53,1.14,1.80),
       (1.53,-3.70,.63,.86),(2.76,-1.97,1.08,.75),(4.69,-2.87,1.33,1.22),
       (2.87,-4.7,.91,1.13),(5.03,-5.86,1.39,1.36),(4.10,-8.52,1.38,1.42),(2.08,-9.70,1.02,1.03)])
P=np.column_stack([np.exp(-.5*(((x-u)/sx)**2+((y-h)/sy)**2)) for u,h,sx,sy in centers])
P*=fade[:,None]/np.maximum(1,P.sum(1,keepdims=True))
P[P<.003]=0
# Each retained field needs GLR observations. Each cm coefficient is bounded.
print('GLR support', np.round(P[idx].max(0),2))
P=P[:,P[idx].max(0)>.09]
amplitude=.145
N=P.shape[1]
for k,field in enumerate(P.T):
    dp=n*(amplitude*field[:,None])
    dn=sc.normals(v+dp,f)-n
    assert np.max(abs(dp[~safe]))==0 and np.max(abs(dn[blocked]))==0
    prim['targets'].append(dict(POSITION=sc.add_array(head,blob,dp[weld]),NORMAL=sc.add_array(head,blob,dn[weld])))
    model['extras']['targetNames'].append('relief'+str(k))
    model['weights'].append(0.)
# Validate both signs plus mixed peaks at the interactive clamp.
def facevec(v):
    a,b,c=v[f].transpose(1,0,2)
    return np.cross(b-a,c-a)
orig=facevec(v)
area=(orig**2).sum(1)
rng=np.random.default_rng(18)
for u in np.vstack([np.ones(N),-np.ones(N),rng.choice([-1.,1.],size=(40,N))]):
    shaped=v+n*(amplitude*(P*u).sum(1))[:,None]
    assert np.all((facevec(shaped)*orig).sum(1)[area>1e-15]>0)
print('Fields',N,'Affected',np.count_nonzero(P.sum(1)),'Landmarks',np.count_nonzero(P[idx].sum(1)),'max mm',np.max(P.sum(1))*10*amplitude)
sc.write_glb(dst/'GNM.glb',head,blob)
table=[]
for h in idx:
    u=n[h].round(6).tolist()
    for k in np.flatnonzero(P[h]):
        u.extend([int(k),round(float(P[h,k]),6)])
    table.append(u if len(u)>3 else None)
js=(D/'patches.js.txt').read_text().replace('__MAP__',json.dumps(table,separators=(',',':'))).replace('__COUNT__',str(N)).replace('__AMPLITUDE__',str(amplitude))
for filename in ('GNMLive.js','rig.js.txt'):
    t=(src/filename).read_text()
    def hook(a,b):
        global t
        assert t.count(a)==1, a
        t=t.replace(a,b)
    hook('var correspondences=fitData();',js+'\nvar correspondences=fitData();')
    hook('    updateSculpt(true);','    updateSculpt(true);\n    pushRelief();')
    hook('    normal.fill(0);rhs.fill(0);','    reliefRows=0;\n    normal.fill(0);rhs.fill(0);')
    hook('        used++;','        if(reliefMap[i]&&script.fitIdentity)storeRelief(reliefMap[i],dx,dy,dz,exx,ey,ez,weight,rrx,ry,row,rowY,K);\n        used++;')
    hook('    var smooth=good<3', '    solveRelief(confidence,solution,K);\n    var smooth=good<3')
    hook('function loseFace(){','function loseFace(){\n    resetRelief();')
    (dst/filename).write_text(t)
