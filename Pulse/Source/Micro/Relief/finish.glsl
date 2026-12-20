if(castEnabled>.5){
    float matte=clay;
    vec3 lamp=normalize(vec3(-.73,.67,.52));
    if(castMode>.56 && castMode<.62){
        float sweep=1.2*sin(system.getTimeElapsed()*1.49);
        lamp=normalize(vec3(sin(sweep),.40,cos(sweep)));
    }
    float diffuse=clamp(.38+.62*dot(n,lamp),0.,1.);
    float glint=pow(max(0.,dot(n,normalize(lamp+ray))),34.);
    float sheen=pow(1.-abs(clamp(dot(n,ray),0.,1.)),3.);
    vec3 chalk=mix(vec3(.205,.224,.262),vec3(.949,.919,.879),diffuse);
    chalk+=vec3(.125,.115,.101)*glint+vec3(.136,.156,.176)*sheen;
    chalk*=1.+.78*reliefOcclusion+coarseLight;
    chalk*=mix(1.,lipShadow,detail)*(1.-.146*lip);
    // Store the teeth, tongue and eyes as independent anatomy, with soft slate highlights.
    float exterior=skin*smoothstep(-.09,.003,uv.x);
    vec3 core=vec3(.935,.888,.84)*dot(color,vec3(.24,.69,.07));
    core=mix(core,mix(vec3(.092,.090,.086),vec3(.90,.876,.827),.24+.68*eyeColor.g)*(.57+.43*diffuse),eyes);
    core+=eyes*vec3(.74,.77,.8)*(1.-smoothstep(.002,.009,length(iris-vec2(.013,.011))));
    vec3 stone=mix(core,chalk,exterior);
    color*=(1.+.70*reliefOcclusion+coarseLight)*(1.-.05*lip);
    color=mix(color,stone,matte);
}
