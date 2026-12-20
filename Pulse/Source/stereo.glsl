input_texture_2d atlasA;
input_texture_2d atlasB;
input_texture_2d atlasC;
input_vec4 coverage;
input_vec4 shiftPixel;
output_vec4 result;

// Local normal-direction stereo. Solve a scalar displacement per patch in mm.
// Each of the three rows below is a pair of observations AB, AC, BC.
// No directional light model or assumed light direction enters this solve.
vec3 samplesAt(vec2 p){
    return (vec3(atlasA.sample(p).r,atlasB.sample(p).r,atlasC.sample(p).r)-.5)/1.68;
}
vec3 avgPair(vec3 v){return .5*(v.xxy+v.yzz);}
vec3 pairDiff(vec3 v){return v.yzz-v.xxy;}
vec3 productPair(vec3 v){return v.xxy*v.yzz;}
vec3 robust3(vec3 q){return 1./(1.+q*q);}
void main(){
    vec2 p=shiftPixel.zw;
    if(coverage.w>.5){result=atlasA.sample(p);return;}
    vec4 a=atlasA.sample(p),b=atlasB.sample(p),c=atlasC.sample(p);
    vec3 w=vec3(a.g,b.g,c.g)*coverage.xyz;
    vec3 center=(vec3(a.r,b.r,c.r)-.5)/1.68;
    vec3 parallaxX=pairDiff(vec3(a.b,b.b,c.b))/.235;
    vec3 parallaxY=pairDiff(vec3(a.a,b.a,c.a))/.235;
    float stride=1.45;
    vec2 x=vec2(stride/512.,0.),y=x.yx;
    vec3 l=samplesAt(p-x),r=samplesAt(p+x),u=samplesAt(p+y),d=samplesAt(p-y);
    vec3 ul=samplesAt(p+y-x),ur=samplesAt(p+y+x),dl=samplesAt(p-y-x),dr=samplesAt(p-y+x);
    vec3 mean=(center+l+r+u+d+ul+ur+dl+dr)/9.;
    vec3 mag=center*center+l*l+r*r+u*u+d*d+ul*ul+ur*ur+dl*dl+dr*dr-9.*mean*mean;
    vec3 cov=productPair(center)+productPair(l)+productPair(r)+productPair(u)+productPair(d)
            +productPair(ul)+productPair(ur)+productPair(dl)+productPair(dr)-9.*productPair(mean);
    vec3 corr=cov*inversesqrt(max(productPair(max(mag,vec3(0.))),vec3(0.000000001)));
    // Centre, right, left, upper and lower gradient constraints, least squares.
    // Band-pass samples already remove smooth light. Discount only a quarter
    // of the remaining patch mean. Full subtraction erases ramp disparity.
    float stepMm=stride*(200./512.);
    vec3 gx=parallaxX/stepMm,gy=parallaxY/stepMm;
    vec3 j0=.5*(gx*avgPair(r-l)+gy*avgPair(u-d));
    vec3 jr=gx*avgPair(r-center)+.5*gy*avgPair(ur-dr);
    vec3 jl=gx*avgPair(center-l)+.5*gy*avgPair(ul-dl);
    vec3 ju=gy*avgPair(u-center)+.5*gx*avgPair(ur-ul);
    vec3 jd=gy*avgPair(center-d)+.5*gx*avgPair(dr-dl);
    vec3 e0=pairDiff(.25*mean-center),er=pairDiff(.25*mean-r),el=pairDiff(.25*mean-l),eu=pairDiff(.25*mean-u),ed=pairDiff(.25*mean-d);
    vec3 numer=2.*e0*j0+er*jr+el*jl+eu*ju+ed*jd;
    vec3 denom=2.*j0*j0+jr*jr+jl*jl+ju*ju+jd*jd;
    vec3 height=numer/(denom+.00028);
    vec3 error=max(vec3(0.),2.*e0*e0+er*er+el*el+eu*eu+ed*ed-numer*height);
    vec3 baseline=sqrt(parallaxX*parallaxX+parallaxY*parallaxY);
    vec3 reliable=productPair(w)*smoothstep(vec3(.13),vec3(.38),baseline);
    reliable*=smoothstep(vec3(.19),vec3(.84),corr);
    reliable*=denom/(denom+.00064);
    reliable*=1./(1.+error/(.00035+.29*avgPair(mag)));
    reliable*=1.-smoothstep(vec3(.42),vec3(.88),abs(height));
    float strength=dot(reliable,vec3(1.));
    float measured=dot(reliable,height)/(.27+strength);
    // Independent fallback cue. Preserve detail shared by several views,
    // suppress single-view light edges and chromatic changes.
    vec3 agree=productPair(w)*robust3(pairDiff(center)/.055)*(.28+.72*smoothstep(vec3(-.15),vec3(.82),corr));
    vec3 consensus=w*vec3(1.16,.85,.85)*(.12+agree.xxy+agree.yzz);
    float sum=dot(consensus,vec3(1.));
    float high=dot(center,consensus)/(.026+sum);
    float support=clamp(dot(agree,vec3(1.)),0.,1.);
    float signal=high*inversesqrt(.0145+high*high)*smoothstep(.003,.024,abs(high));
    float stable=signal*(.49+.71*support);
    float value=clamp(stable+measured/.70,-.99,.99);
    // R combined relief, G visibility, B stereo confidence, A stereo alone.
    result=vec4(.5+.5*value,smoothstep(.045,.18,sum),min(1.,strength),.5+.5*measured/.70);
}
