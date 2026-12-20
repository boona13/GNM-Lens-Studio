if(abs(castMode-.54)<.006||abs(castMode-.555)<.006||abs(castMode-.515)<.006){
    // Midnight ceramic under two narrow strips and a warm grazing light.
    float lit=clamp(.37+.63*dot(n,normalize(vec3(-.73,.55,.43))),0.,1.);
    float hot=max(0.,dot(n,normalize(vec3(-.84,.57,.49)+ray)));
    float edgeR=clamp(dot(n,normalize(vec3(.96,.10,-.27))),0.,1.);
    float edgeL=clamp(dot(n,normalize(vec3(-1.,.09,-.29))),0.,1.);
    float wrap=pow(1.-max(0.,min(1.,dot(n,ray))),2.7);
    float cobalt=pow(max(0.,dot(n,normalize(vec3(.59,-.41,.39)))),3.);
    vec3 glaze=mix(vec3(.027,.077,.166),vec3(.35,.72,.95),lit*lit);
    glaze+=vec3(.052,.17,.34)*cobalt+vec3(.36,.46,.50)*pow(hot,36.);
    glaze+=vec3(.16,.49,.78)*edgeL*edgeL+vec3(1.12,.51,.22)*pow(edgeR,2.2);
    glaze+=wrap*(vec3(.12,.25,.39)+vec3(.93,.26,.06)*smoothstep(.03,.65,n.x));
    glaze*=mix(1.,lipShadow,detail)*(1.-.16*lip);
    if(abs(castMode-.54)<.006){
        float response=abs(unpackedGrid.z);
        float crease=smoothstep(.029,.286,response);
        vec3 fire=mix(vec3(1.,.32,.054),vec3(1.,.94,.53),smoothstep(.08,.36,response));
        glaze=mix(glaze*.80,fire,crease);
    }
    if(abs(castMode-.515)<.006){
        float countWeight=clamp(unpackedGrid.w,0.,1.);
        glaze=mix(glaze*.43,vec3(.04,.96,.77)*(.55+.5*lit),sqrt(countWeight));
    }
    color+=eyes*(vec3(.044,.085,.112)+vec3(.62,.87,1.)*(1.-smoothstep(.002,.008,length(iris-vec2(.011,.010)))));
    color=mix(color,glaze,skin*smoothstep(-.07,.002,uv.x));
}
