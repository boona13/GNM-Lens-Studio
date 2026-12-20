"""Resample only the front skin onto a compact regular lattice.
Barycentric weights are fixed once, independently of pose, for every target.
The visible 60k mesh does not change. Dependency is NumPy only.
"""
import json,struct,uuid
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
def uid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,'pulse.proxy.'+name))
def build(inp,out):
    f=inp.open('rb')
    _,_,_,j,_=struct.unpack('<4s4I',f.read(20))
    h=json.loads(f.read(j)); f.read(8)
    start=f.tell()
    def read(i):
        a=h['accessors'][i];v=h['bufferViews'][a['bufferView']]
        f.seek(start+v.get('byteOffset',0))
        return np.frombuffer(f.read(v['byteLength']),'<f4' if i!=6 else '<u2').reshape(a['count'],-1)
    p=read(0).astype('f8');uv=read(3)
    faces=read(6).reshape(-1,3)
    use=(p[:,2]>-5)&(uv[:,0]<.245)&(uv[:,0]>=-.005)
    tri=faces[use[faces].all(axis=1)]
    # At each grid point choose the frontmost triangle in GNM rest space.
    w=53; height=71; step=.27
    xy=(p[:,:2]+[0,3])/step+[w//2,height//2]
    a,b,c=xy[tri].transpose(1,0,2)
    u=b-a;v=c-a
    det=u[:,0]*v[:,1]-u[:,1]*v[:,0]
    grid=np.full((height,w),-100.)
    pick=np.zeros((height,w),int)
    coeff=np.zeros((height,w,3))
    lo=np.ceil(np.minimum(a,np.minimum(b,c))).astype(int)
    hi=np.floor(np.maximum(a,np.maximum(b,c))).astype(int)
    for i in np.flatnonzero((abs(det)>1e-8)&np.all(hi>=lo,1)):
        for y in range(max(0,lo[i,1]),min(height,hi[i,1]+1)):
            for x in range(max(0,lo[i,0]),min(w,hi[i,0]+1)):
                dx=x-a[i,0];dy=y-a[i,1]
                j=(dx*v[i,1]-dy*v[i,0])/det[i];k=(dy*u[i,0]-dx*u[i,1])/det[i]
                if min(1-j-k,j,k)<-1.e-8:continue
                t=[1-j-k,j,k];z=t@p[tri[i],2]
                if z>grid[y,x]:
                    grid[y,x]=z;pick[y,x]=i;coeff[y,x]=t
    vv=np.arange(w*height).reshape(height,w)[:-1,:-1].reshape(-1,1)
    ix=np.vstack([vv+[0,1,w],vv+[w,1,w+1]])
    ix=ix[np.all(grid.ravel()[ix]>-50,1)]
    verts,inv=np.unique(ix,return_inverse=True)
    ids=tri[pick.ravel()[verts]]
    weights=coeff.reshape(-1,3)[verts,:,None]
    chunks=bytearray()
    for i,acc in enumerate(h['accessors']):
        view=h['bufferViews'][acc['bufferView']]
        if i==6:q=inv.astype('<u2').reshape(-1,1)
        else:
            q=(read(i)[ids]*weights).sum(1)
            if i==4:q=(.01+.98*(np.column_stack([verts%w-w//2,height//2-verts//w])*step/20+.5))/9
            if i==1:q/=np.maximum(1e-8,np.linalg.norm(q,axis=1,keepdims=True))
            q=q.astype('<f4')
        assert np.isfinite(q).all()
        view.update(byteOffset=len(chunks),byteLength=q.nbytes)
        acc.update(count=len(q),min=q.min(0).tolist(),max=q.max(0).tolist())
        chunks+=q.tobytes()
        chunks+=bytes(-len(chunks)%4)
    f.close()
    h['buffers'][0]['byteLength']=len(chunks)
    data=json.dumps(h,separators=(',',':')).encode()
    data+=b' '*(-len(data)%4)
    with out.open('wb') as z:
        z.write(struct.pack('<4s4I',b'glTF',2,28+len(chunks)+len(data),len(data),0x4e4f534a))
        z.write(data);z.write(struct.pack('<2I',len(chunks),0x004e4942));z.write(chunks)
    # Lens Studio generates the prefab object IDs from its asset IDs.
    # Reuse the imported descriptor to keep those IDs consistent.
    out.with_suffix('.glb.meta').write_bytes((D/'Registration.import').read_bytes())
    print('Registration surface',len(verts),'vertices,',len(ix),'triangles',uid('be6c27c3-df99-4bd2-9e6d-728c7bfc90a2'))
if __name__=='__main__':build(D/'build/GNM.glb',D/'build/Registration.glb')
