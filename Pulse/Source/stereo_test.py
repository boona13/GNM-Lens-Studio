"""Numerical sign, observability and rejection tests for the local disparity fit.
Synthetic band-pass patches, not a physical ground-truth face."""
import numpy as np
def smooth(a,b,v):
    t=np.clip((v-a)/(b-a),0,1)
    return t*t*(3-2*t)
def test(height=0.,baseline=.72,visibility=1.,freq=.71):
    stride=1.45*(200/512)
    rays=np.array([0.,-baseline/2,baseline/2])
    p=np.arange(1024).reshape(-1,1)*.04
    def im(dx,dy):
        return .093*np.sin(freq*(p+stride*(dx+.25*dy)-height*rays))+.032*np.sin((p+dx*stride-.3*dy*stride-height*rays)*1.51)
    c,l,r,u,d,ul,ur,dl,dr=[im(*p) for p in [(0,0),(-1,0),(1,0),(0,1),(0,-1),(-1,1),(1,1),(-1,-1),(1,-1)]]
    pair=lambda a:a[...,[1,2,2]]-a[...,[0,0,1]]
    avg=lambda a:(a[...,[1,2,2]]+a[...,[0,0,1]])*.5
    prod=lambda a:a[...,[1,2,2]]*a[...,[0,0,1]]
    xy=np.array([c,l,r,u,d,ul,ur,dl,dr])
    mean=np.mean(xy,axis=0)
    mag=np.sum((xy-mean)**2,axis=0)
    rho=np.sum(prod(xy-mean),axis=0)/np.sqrt(np.maximum(prod(mag),1e-9))
    gx=pair(rays)/stride
    J=gx*avg(np.array([.5*(r-l),.5*(r-l),r-c,c-l,.5*(ur-ul),.5*(dr-dl)]))
    E=pair(.25*mean-np.array([c,c,r,l,u,d]))
    N=(E*J).sum(0);D=(J*J).sum(0)
    h=N/(D+.00028)
    e=np.maximum(0.,(E*E).sum(0)-N*h)
    q=visibility*smooth(.13,.38,abs(pair(rays)))*smooth(.19,.84,rho)
    q*=D/(D+.00064)/(1+e/(.00035+.29*avg(mag)))
    q*=1-smooth(.42,.88,abs(h))
    return (q*h).sum(1)/(.27+q.sum(1))
if __name__=='__main__':
    assert np.max(np.abs(test(.2,0)))==0 and np.max(np.abs(test(.2,visibility=0)))==0
    assert np.max(np.abs(test(0.)))<1e-6
    assert .08<np.median(test(.25))<.29 and -.29<np.median(test(-.25))<-.08
    print('Pass: stereo sign, equal views, missing baseline and occlusion')
