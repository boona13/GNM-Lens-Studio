input_texture_2d pastTex;
input_vec4 zoneA;
input_vec4 zoneB;
input_vec4 memoryMode;
input_texture_2d baseTexture;
input_vec4 colorInput1;
input_texture_2d heightTex;
input_vec4 coverage;
output_vec4 wireCoords;
output_vec3 displaced;
output_vec3 corrected;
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
float surfaceHeight(vec2 loc,vec2 stepX,vec2 stepY){
    vec3 center=baseTexture.sampleLod(loc,0.).rgb;
    vec3 r=baseTexture.sampleLod(loc+stepX,0.).rgb;
    vec3 l=baseTexture.sampleLod(loc-stepX,0.).rgb;
    vec3 t=baseTexture.sampleLod(loc+stepY,0.).rgb;
    vec3 b=baseTexture.sampleLod(loc-stepY,0.).rgb;
    vec3 nearY=(l+r+t+b)*.25;
    vec2 offA=1.34*(stepX+stepY);
    vec2 offB=1.34*(stepX-stepY);
    vec3 farY=.25*(baseTexture.sampleLod(loc+offA,0.).rgb+baseTexture.sampleLod(loc-offA,0.).rgb+
             baseTexture.sampleLod(loc+offB,0.).rgb+baseTexture.sampleLod(loc-offB,0.).rgb);
    vec3 y=vec3(.254,.635,.111);
    vec3 diff=center-(.45*nearY+.55*farY);
    float d=dot(diff,y);
    float L=dot(nearY,y);
    float pigment=1.-.80*smoothstep(.035,.146,length(diff-vec3(d)));
    float trust=pigment*smoothstep(.032,.166,L)*(1.-smoothstep(.85,.99,L));
    float signal=d/(.12+L);
    float amplitude=signal/sqrt(.029+signal*signal);
    amplitude*=smoothstep(.004,.028,abs(signal));
    return amplitude*trust;
}
void main(){
    wireCoords=vec4(floor(system.getSurfaceUVCoord1()*9.)*.125,0.,0.);
    vec2 chart=(fract(9.*system.getSurfaceUVCoord1())-.01)/.98;
    vec3 p=system.getSurfacePositionWorldSpace();
    vec3 axis=normalize(system.getSurfaceNormalWorldSpace());
    vec2 uv=system.getSurfaceUVCoord0();
    float vertical=min(uv.y,1.-uv.y);
    float mode=colorInput1.g;
    float strength=colorInput1.b;
    float guard=smoothstep(.019,.035,uv.x)*(1.-smoothstep(.054,.155,uv.x));
    guard*=smoothstep(.478,.48,vertical)*(1.-smoothstep(.4805,.499,vertical));
    float facing=dot(axis,normalize(system.getCameraPosition()-p));
    guard*=smoothstep(.18,.66,facing);
    displaced=p;
    corrected=axis;
    if(coverage.z>.5){
        vec4 tag=heightTex.sampleLod(chart,0.);
        wireCoords.zw=guard*coverage.x*vec2(tag.g,tag.b);
    }
    if(mode<.92 && strength>.0001 && guard>.001 && colorInput1.a>.90){
        vec4 tap=heightTex.sampleLod(chart,0.);
        // The stereo-only diagnostic must show no live contrast contribution.
        float stereo=coverage.y;
        float scanActive=coverage.w*coverage.x;
        float history=stereo>.5?1.:scanActive*mix(.52,.955,tap.g);
        float scale=.070*guard*min(1.,strength);
        float h=0.;
        vec3 G=vec3(0.);
        bool needLive=memoryMode.x<.5||pastTex.sampleLod(chart,0.).g<.145;
        if(history<.999&&needLive){
            vec4 clip=system.getMatrixProjectionView()*vec4(p,1.);
            vec2 loc=.5+.5*clip.xy/max(clip.w,.1);
            mat4 pr=system.getMatrixProjection();
            vec2 cm=.5*abs(vec2(pr[0].x,pr[1].y))/max(clip.w,1.);
            vec2 radius=clamp(cm*.183,vec2(.0036,.0021),vec2(.020,.014));
            vec2 stepX=vec2(radius.x,0.);
            vec2 stepY=vec2(0.,radius.y);
            loc=clamp(loc,2.*radius,1.-2.*radius);
            h=surfaceHeight(loc,stepX,stepY);
            vec2 dx=stepX*.46;
            vec2 dy=stepY*.46;
            float horizontal=surfaceHeight(loc+dx,stepX,stepY)-surfaceHeight(loc-dx,stepX,stepY);
            float verticalSlope=surfaceHeight(loc+dy,stepX,stepY)-surfaceHeight(loc-dy,stepX,stepY);
            vec2 grad=vec2(horizontal,verticalSlope)*scale*cm/(.92*radius);
            vec3 eye=(system.getMatrixView()*vec4(p,1.)).xyz;
            G=vec3(grad,dot(grad,eye.xy)/max(1.,-eye.z));
            G=(system.getMatrixViewInverse()*vec4(G,0.)).xyz;
        }
        if(history>.0&&needLive){
            vec4 channel=vec4(1.-stereo,0.,0.,stereo);
            vec2 dx=vec2(.0039,0.);
            vec2 dy=dx.yx;
            float hx=dot(channel,heightTex.sampleLod(chart+dx,0.)-heightTex.sampleLod(chart-dx,0.));
            float hy=dot(channel,heightTex.sampleLod(chart+dy,0.)-heightTex.sampleLod(chart-dy,0.));
            float valid=scanActive*smoothstep(.0,.35,tap.g);
            float baked=valid*(2.*dot(channel,tap)-1.);
            vec3 gradient=vec3(hx,hy,0.)*(valid*scale/(.0039*20.));
            G=mix(G,(system.getMatrixWorld()*vec4(gradient,0.)).xyz,history);
            h=mix(h,baked,history);
        }
        // Rest and expression occupy independent channels. The expression
        // response is multiplied by the current drive, even on skipped frames.
        if(memoryMode.x>.5){
            vec4 v=pastTex.sampleLod(chart,0.);
            float learned=smoothstep(.008,.145,v.g);
            float activation=localDrive(chart,zoneA,zoneB);
            vec2 localPos=20.*(chart-.5)-vec2(0.,3.);
            float interior=smoothstep(-10.4,-8.2,localPos.y)*(1.-smoothstep(5.1,6.9,localPos.y));
            float eyeEdge=length(vec2((abs(localPos.x)-3.1)/1.38,localPos.y/.68));
            interior*=smoothstep(.65,1.28,eyeEdge);
            float k=interior*activation*smoothstep(.001,.31,v.a)*memoryMode.y;
            float coeff=(2.*v.b-1.)*k;
            float keep=scanActive*smoothstep(.02,.62,tap.g);
            float hw=(1.-.35*keep);
            float baseH=hw*(2.*v.r-1.)+keep*(.35*(2.*tap.r-1.)+.65*(2.*tap.a-1.));
            float curve=clamp(baseH+.97*coeff,-1.,1.);
            vec2 off=vec2(.0039,0.);
            vec4 mx=pastTex.sampleLod(chart+off,0.)-pastTex.sampleLod(chart-off,0.);
            vec4 my=pastTex.sampleLod(chart+off.yx,0.)-pastTex.sampleLod(chart-off.yx,0.);
            vec2 gradM=hw*vec2(mx.r,my.r)+.97*k*vec2(mx.b,my.b);
            if(keep>.0){
                vec4 sx=heightTex.sampleLod(chart+off,0.)-heightTex.sampleLod(chart-off,0.);
                vec4 sy=heightTex.sampleLod(chart+off.yx,0.)-heightTex.sampleLod(chart-off.yx,0.);
                gradM+=keep*(.35*vec2(sx.r,sy.r)+.65*vec2(sx.a,sy.a));
            }
            vec3 drift=vec3(gradM*(scale/(.0039*20.)),0.);
            G=mix(G,(system.getMatrixWorld()*vec4(drift,0.)).xyz,learned);
            h=mix(h,curve,learned);
            wireCoords.zw=vec2(guard*learned*coeff,guard*v.g);
        }
        displaced=p+axis*(scale*h);
        G-=axis*dot(axis,G);
        corrected=normalize(axis-G*inversesqrt(1.+dot(G,G)*2.95));
    }
}
