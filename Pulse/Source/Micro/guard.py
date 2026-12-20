"""Soft displacement envelope in the existing upper 2% of UV0.V, leaving UV1 alone."""
from pathlib import Path as P
import sys,shutil,numpy as np
from limit import envelope
from geo.dense import read_header,attr,smooth
def protect(src,dst):
    shutil.copyfile(src,dst)
    with dst.open('r+b') as z:
        h,k=read_header(z)
        pr=h['meshes'][0]['primitives'][0]
        a=pr['attributes']
        v=attr(z,h,k,a['POSITION'])
        x,y,depth=v.T
        uv=attr(z,h,k,a['TEXCOORD_0'])
        faces=attr(z,h,k,pr['indices']).astype(int).reshape(-1,3)
        xx=abs(x)
        # Limit displacement near the alar rim, eyes, ears, lips and under the jaw.
        g=smooth(-3.45,-.64,depth)*smooth(6.78,5.6,xx)*smooth(-12.5,-10.42,y)
        g*=smooth(6.04,4.85,y)
        g*=.28+.72*smooth(.50,1.23,np.sqrt(((xx-1.27)/1.31)**2+((y+4.19)/.81)**2))
        g*=smooth(.74,1.10,np.sqrt((x/3.84)**2+((y+7.03)/2.04)**2))
        g*=smooth(.52,.98,np.sqrt(((xx-3.14)/1.8)**2+((y+.20)/.85)**2))
        # Keep short edges out of the displacement pass. Use the same weight
        # across UV copies so that the depth buffer stays watertight.
        _,w=np.unique(v,axis=0,return_inverse=True)
        w=w.reshape(-1)
        i,j=faces.ravel(),np.roll(faces,1,axis=1).ravel()
        length=np.linalg.norm(v[i]-v[j],axis=1)
        da=np.bincount(w[i],weights=length)/np.maximum(1,np.bincount(w[i]))
        g*=smooth(.024,.066,da[w])*smooth(.36,.19,da[w])
        cap=envelope(z,h,k,v,attr(z,h,k,a['NORMAL']),faces,w)
        # Under-eye triangles can compress further during a squint.
        cap=np.minimum(cap,.19+.81*smooth(.33,1.,np.sqrt(((xx-3.12)/1.18)**2+((y+1.44)/.69)**2)))
        ok=(uv[:,0]>.018)&(uv[:,0]<.22)&(uv[:,1]>.4799)
        a0=h['accessors'][a['TEXCOORD_0']]
        hi=a0['max'][1]
        uv[ok,1]=np.maximum(uv[ok,1],.48+(hi-.48)*(1.-g[ok]))
        # Invert the shader smoothstep to encode the cap in UV0.V.
        guard=np.minimum(1.-smooth(.4805,.499,uv[:,1]),cap)
        inv=.5-np.sin(np.arcsin(np.clip(2*guard-1,-1.,1.))/3.)
        uv[ok,1]=np.maximum(uv[ok,1],.4805+inv[ok]*.0185)
        z.seek(k+h['bufferViews'][a0['bufferView']]['byteOffset']+a0.get('byteOffset',0))
        uv.tofile(z)
        print('active',sum(ok&(uv[:,1]<.499)),'fully weighted',sum(ok&(uv[:,1]<.481)))
if __name__=='__main__':
    d=P(__file__).resolve().parent
    protect(d/'geo/built/GNM.glb',d/'build/GNM.glb')
