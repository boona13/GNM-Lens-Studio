input_texture_2d baseTexture;
input_vec4 colorInput1;
output_vec3 displaced;
output_vec3 corrected;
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
    return amplitude;
}
void main(){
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
    if(mode<.92 && strength>.0001 && guard>.001 && colorInput1.a>.90){
        vec4 clip=system.getMatrixProjectionView()*vec4(p,1.);
        vec2 loc=.5+.5*clip.xy/max(clip.w,.1);
        mat4 pr=system.getMatrixProjection();
        vec2 cm=.5*abs(vec2(pr[0].x,pr[1].y))/max(clip.w,1.);
        vec2 radius=clamp(cm*.183,vec2(.0036,.0021),vec2(.020,.014));
        vec2 stepX=vec2(radius.x,0.);
        vec2 stepY=vec2(0.,radius.y);
        loc=clamp(loc,2.*radius,1.-2.*radius);
        // The very same signed height function drives positions and the
        // central differences used for smooth vertex normals. Lengths in cm.
        float h=surfaceHeight(loc,stepX,stepY);
        float scale=.070*guard*min(1.,strength);
        displaced=p+axis*(scale*h);
        vec2 dx=stepX*.46;
        vec2 dy=stepY*.46;
        float horizontal=surfaceHeight(loc+dx,stepX,stepY)-surfaceHeight(loc-dx,stepX,stepY);
        float verticalSlope=surfaceHeight(loc+dy,stepX,stepY)-surfaceHeight(loc-dy,stepX,stepY);
        vec2 grad=vec2(horizontal,verticalSlope)*scale*cm/(.92*radius);
        vec3 eye=(system.getMatrixView()*vec4(p,1.)).xyz;
        vec3 G=vec3(grad,dot(grad,eye.xy)/max(1.,-eye.z));
        G=(system.getMatrixViewInverse()*vec4(G,0.)).xyz;
        G-=axis*dot(axis,G);
        corrected=normalize(axis-G*inversesqrt(1.+dot(G,G)*2.95));
    }
}
