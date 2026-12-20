"""Bound the signed area change for independent normal displacements.
The three linear and three cross terms are bounded in absolute value.
The bound holds in unscaled model space for each tested pose.
"""
from geo.dense import unit,attr
import numpy as np
def envelope(z,h,k,p,n,tri,w):
    mesh=h['meshes'][0]
    prim=mesh['primitives'][0]
    names=mesh['extras']['targetNames']
    def get(name,what):return attr(z,h,k,prim['targets'][names.index(name)][what])
    tests=[{}, {'cheek_raiser_l':.9,'cheek_raiser_r':.9,'sculpt_eye_l':1.4,'sculpt_eye_r':1.4,'eyes_closed_l':.8,'eyes_closed_r':.8},
           {'fittedMouth9':1.,'lip_corner_puller_l':.85,'lip_corner_puller_r':.85,'sculpt_smile_l':1.4,'sculpt_smile_r':1.4,'sculpt_cheek_l':1.,'sculpt_cheek_r':1.},
           {'sculpt_brow_l':1.4,'sculpt_brow_r':1.4,'inner_brow_raiser_l':.7,'inner_brow_raiser_r':.7},
           {name:1.4 for name in names if name.startswith('sculpt_')}]
    cap=np.ones(w.max()+1)
    for pose in tests:
        pos,normal=p.astype(float),n.astype(float)
        for name,f in pose.items():
            pos+=f*get(name,'POSITION')
            normal+=f*get(name,'NORMAL')
        a,b,c=pos[tri].transpose(1,0,2)
        na,nb,nc=(.070*unit(normal))[tri].transpose(1,0,2)
        u,v=b-a,c-a
        A=np.cross(u,v)
        d=A/np.maximum(1.e-20,(A*A).sum(1))[:,None]
        def bound(x,y):
            return abs((np.cross(x,y)*d).sum(1))
        linear=bound(na,u-v)+bound(nb,v)+bound(u,nc)
        mixed=bound(na,nb)+bound(nb,nc)+bound(nc,na)
        # For s<=1, s*linear+s*s*mixed <= s*(linear+mixed).
        fac=np.minimum(1,.53/np.maximum(linear+mixed,1.e-10))
        for id in tri.T:np.minimum.at(cap,w[id],fac)
    return cap[w]
