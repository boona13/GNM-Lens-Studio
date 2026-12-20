input_texture_2d pastTex;
input_vec4 zoneA;
input_vec4 zoneB;
input_vec4 memoryMode;
input_texture_2d baseTexture;
input_vec4 photoPixel;
input_vec4 shiftPixel;
output_vec4 result;
// Continuous right/left weights in the rest chart. GNM anatomical left is +x.
// Used identically by accumulation and vertex playback.
float localDrive(vec2 coord,vec4 faceA,vec4 faceB){
    vec2 q=20.*(coord-.5)-vec2(0.,3.);
    float side=smoothstep(-1.2,1.2,q.x);
    float brow=mix(faceA.y,faceA.x,side);
    float cheek=mix(faceA.w,faceA.z,side);
    float outer=smoothstep(1.2,2.4,abs(q.x));
    float upper=smoothstep(-.6,1.48,q.y);
    float lower=1.-smoothstep(-4.9,-1.65,q.y);
    float crease=mix(max(faceB.x,.52*cheek),cheek,outer);
    float bottom=max(cheek,max(faceB.y,faceB.z*(1.-.67*outer)));
    float mid=mix(crease,bottom,lower);
    float crest=clamp(mix(mid,brow,upper),0.,1.);
    return smoothstep(.07,.95,crest);
}
void main(){
    vec2 uv=photoPixel.xy;
    // Pull the parallax differential back to the shared rest-pose chart.
    vec2 u=dFdx(uv),v=dFdy(uv),d=shiftPixel.xy;
    float det=u.x*v.y-u.y*v.x;
    vec2 ij=vec2(d.x*v.y-d.y*v.x,d.y*u.x-d.x*u.y)*(sign(det)/max(1.e-11,abs(det)));
    vec2 slope=200.*(ij.x*dFdx(shiftPixel.zw)+ij.y*dFdy(shiftPixel.zw));
    // Normalized local band-pass on skin in chart units. Symmetric pairs
    // cancel first-order changes in brightness, including a broad light ramp.
    vec2 a=u*4.65,b=v*4.65;
    vec3 center=baseTexture.sample(uv).rgb;
    vec3 nearY=.25*(baseTexture.sample(uv+a).rgb+baseTexture.sample(uv-a).rgb+
            baseTexture.sample(uv+b).rgb+baseTexture.sample(uv-b).rgb);
    vec2 e=1.27*(a+b), f=1.27*(a-b);
    vec3 farY=.25*(baseTexture.sample(uv+e).rgb+baseTexture.sample(uv-e).rgb+
            baseTexture.sample(uv+f).rgb+baseTexture.sample(uv-f).rgb);
    vec3 y=vec3(.254,.635,.111);
    vec3 meanY=mix(nearY,farY,.54);
    float L=dot(y,meanY);
    float C=dot(y,center);
    float band=(C-L)/max(.065,L+.012);
    float t=smoothstep(.065,.18,L)*(1.-smoothstep(.78,.97,L));
    t*=1.-smoothstep(.77,.995,max(center.r,max(center.g,center.b)));
    t*=1.-smoothstep(.045,.18,length(center-meanY-vec3(C-L))/max(.25,L));
    t*=smoothstep(.30,.67,photoPixel.z);
    t*=1.-smoothstep(.25,.51,abs(band));
    vec2 margin=min(uv,1.-uv);
    t*=smoothstep(.008,.037,min(margin.x,margin.y));
    t*=smoothstep(.000000025,.00000027,abs(det));
    t*=1.-smoothstep(1.9,3.3,length(slope));
    vec2 label=system.getSurfaceUVCoord0();
    t*=1.-step(.24,label.x);
    result=vec4(.5+1.68*clamp(band,-.295,.295),t,.5+.235*clamp(slope,vec2(-2.),vec2(2.)));
    if(memoryMode.x>.5){
        vec2 st=shiftPixel.zw;
        // For this rest-pose raster every pixel lands on its own texel.
        // Snap to centres so iterative bilinear diffusion cannot erase features.
        vec2 centre=(floor(st*512.)+.5)/512.;
        vec4 hist=pastTex.sample(centre);
        if(memoryMode.y<.5)hist=vec4(.5,0.,.5,0.);
        float drive=localDrive(st,zoneA,zoneB);
        float closeEyes=zoneB.w*(1.-smoothstep(.035,.125,abs(st.y-.65)));
        float quality=t*memoryMode.z*(1.-closeEyes);
        float z=band*inversesqrt(.012+band*band)*smoothstep(.002,.017,abs(band));
        // RG holds the robust intercept and its capped effective weight.
        float mass=48.*hist.g;
        float rest=mass<.10?0.:2.*hist.r-1.;
        float err=z-rest;
        float neutral=1.-smoothstep(.045,.20,drive);
        float gate=1./(1.+5.2*err*err);
        float w=quality*neutral*mix(1.,gate,smoothstep(2.,10.,mass));
        if(w>.042){
            float alpha=w/max(.31,mass+w);
            rest+=alpha*mix(err,clamp(err,-.33,.33),smoothstep(2.,10.,mass));
            mass=min(48.,mass+w);
        }
        // BA holds a signed expression coefficient and excitation support.
        // The unexcited gap between the estimators is deliberate. Learn the
        // slope only after seeing this spot at rest, with bounded influence.
        float excited=hist.a*12.;
        float slopeFit=excited<.02?0.:2.*hist.b-1.;
        float response=quality*smoothstep(.24,.68,drive)*smoothstep(1.8,5.5,mass);
        if(response>.035){
            float errorZ=clamp(err-drive*slopeFit,-.62,.62);
            float dw=response*drive*drive;
            slopeFit+=response*drive*errorZ/(.72+excited+dw);
            slopeFit=clamp(slopeFit,-.83,.83);
            excited=min(12.,excited+dw);
        }
        // Unbiased quantization for sub-LSB updates on RGBA8. Preserve
        // channels exactly when their gate is closed.
        float jitter=fract(dot(floor(st*512.),vec2(.06711056,.00583715))+memoryMode.w);
        jitter=(fract(52.982*jitter)-.5)*.998/255.;
        result=vec4(w>.042?vec2(.5+.5*rest,mass/48.)+jitter:hist.rg,
                    response>.035?vec2(.5+.5*slopeFit,excited/12.)+jitter:hist.ba);
    }
}
