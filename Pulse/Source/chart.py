"""Exact per-weld material coordinates. Pack grid parity at vertex precision. COLOR_0 is reserved for mouth occlusion."""
import sys,numpy as np,struct,json,shutil
from pathlib import Path as P
d=P(__file__).resolve().parent
def chart(src,dst):
    with src.open('rb') as z:
        raw=z.read(20)
        _,_,_,n,_=struct.unpack('<4s4I',raw)
        h=json.loads(z.read(n))
        meta=z.read(8)
        start=z.tell()
        pr=h['meshes'][0]['primitives'][0]
        def view(name):
            a=h['accessors'][pr['attributes'][name]]
            b=h['bufferViews'][a['bufferView']]
            return a,b.get('byteOffset',0)+a.get('byteOffset',0)
        def read(name,w):
            a,k=view(name)
            assert a['componentType']==5126
            z.seek(start+k)
            return np.fromfile(z,dtype='<f4',count=a['count']*w).reshape(-1,w)
        p=read('POSITION',3)
        uv=read('TEXCOORD_1',2)
        grid=np.rint(uv*8)
        assert np.allclose(uv*8,grid)
        uv[:,0]=np.clip(.5+p[:,0]/20,0,1)
        uv[:,1]=np.clip(.5-(p[:,1]+3.)/20,0,1)
        uv[:]=(grid+.01+.98*uv)/9
        assert np.all(np.floor(uv*9)==grid)
        for name,x in [('TEXCOORD_1',uv)]:
            a,_=view(name)
            a.update(min=x.min(0).tolist(),max=x.max(0).tolist())
        data=json.dumps(h,separators=(',',':')).encode()
        data+=b' '*(-len(data)%4)
        with dst.open('wb') as t:
            t.write(struct.pack('<4s4I',b'glTF',2,src.stat().st_size-n+len(data),len(data),0x4e4f534a))
            t.write(data+meta)
            base=t.tell()
            z.seek(start)
            shutil.copyfileobj(z,t,2**21)
            for name,x in [('TEXCOORD_1',uv)]:
                t.seek(base+view(name)[1]);x.tofile(t)
        print('Chart',len(p), 'vertices, 20 x 20 cm')
if __name__=='__main__':
    chart(P(sys.argv[1]),d/'build/GNM.glb')
