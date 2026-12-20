// Keep all high frequency work on the GPU. Cost is local to visible face fragments.
float castMode = colorInput1.g;
float castEnabled = 1.-step(.92,castMode);
float clay = step(.50,castMode)*(1.-step(.76,castMode));
float coarseLight = 0.;
float reliefOcclusion = 0.;
// UV0.V reserves .480 to .500 on exterior skin for the anatomical guard.
float surfaceGuard = skin*smoothstep(.015,.034,uv.x)*smoothstep(.62,.99,neck);
surfaceGuard *= 1.-smoothstep(.4805,.499,vertical);
surfaceGuard *= 1.-smoothstep(.15,.62,scalp);
surfaceGuard *= smoothstep(.14,.63,facing);
vec2 pitch = max(fwidth(screen),vec2(.000005));
vec3 cell = fwidth(system.getSurfacePositionCameraSpace());
float widthCm = clamp(.070/max(.001,length(cell.xy)*.707),.95,3.45);
vec2 stepUV = max(pitch*1.23,pitch*widthCm);
vec3 Yw = vec3(.254,.635,.111);
if(castEnabled>.5 && surfaceGuard>.001 && colorInput1.b>.001){
    // Crosses at three facial scales. A local exposure ratio attenuates the light gradient.
    vec2 ux=vec2(stepUV.x,0.);
    vec2 uy=vec2(0.,stepUV.y);
    vec2 uv0=clamp(screen,stepUV*6.6,vec2(1.)-stepUV*6.6);
    vec3 east=baseTexture.sample(uv0+ux).rgb;
    vec3 west=baseTexture.sample(uv0-ux).rgb;
    vec3 north=baseTexture.sample(uv0+uy).rgb;
    vec3 south=baseTexture.sample(uv0-uy).rgb;
    vec4 fineBand=vec4(dot(east,Yw),dot(west,Yw),dot(north,Yw),dot(south,Yw));
    vec4 midBand=vec4(dot(baseTexture.sample(uv0+ux*2.65).rgb,Yw),dot(baseTexture.sample(uv0-ux*2.65).rgb,Yw),dot(baseTexture.sample(uv0+uy*2.65).rgb,Yw),dot(baseTexture.sample(uv0-uy*2.65).rgb,Yw));
    vec4 farBand=vec4(dot(baseTexture.sample(uv0+ux*6.2).rgb,Yw),dot(baseTexture.sample(uv0-ux*6.2).rgb,Yw),dot(baseTexture.sample(uv0+uy*6.2).rgb,Yw),dot(baseTexture.sample(uv0-uy*6.2).rgb,Yw));
    float centerY=dot(source,Yw);
    float smoothY=.52*dot(fineBand,vec4(.25))+.48*centerY;
    float broadY=.50*dot(midBand,vec4(.25))+.50*dot(farBand,vec4(.25));
    float invL=1./(.13+.52*smoothY+.48*broadY);
    // Pigment edges and hard boundaries are poor height observations.
    vec3 xEdge=east-west;
    vec3 yEdge=north-south;
    float chroma=length(xEdge-vec3(dot(xEdge,Yw)))+length(yEdge-vec3(dot(yEdge,Yw)));
    float pigment=1.-.82*smoothstep(.056,.215,chroma);
    float trust=surfaceGuard*pigment*smoothstep(.013,.124,smoothY)*(1.-smoothstep(.91,1.,smoothY));
    vec2 gradF=fineBand.xz-fineBand.yw;
    vec2 gradM=midBand.xz-midBand.yw;
    vec2 gradB=farBand.xz-farBand.yw;
    vec2 slope=(.68*gradF+.36*gradM-.115*gradB)*invL;
    float mag=length(slope);
    slope *= smoothstep(.006,.039,mag)/sqrt(1.+mag*mag*5.9);
    vec3 bump = vec3(slope.x,slope.y,0.);
    bump -= n*dot(n,bump);
    float influence = colorInput1.b*trust;
    n = normalize(n-bump*(1.16*influence));
    float signal=(smoothY-broadY)*invL;
    reliefOcclusion = clamp(signal,-.36,.21)*influence;
    coarseLight = clamp((broadY-.43)*.22,-.07,.05)*influence;
}
