// Each cyan isoline follows a real camera-space depth, 2 mm apart.
// No camera luminance, bump lookup or normal map sets their locations.
float wave=samplePos.z*5.;
float width=max(fwidth(wave),.008);
float iso=abs(fract(wave+.5)-.5);
float pen=(1.-smoothstep(.012,.016+width*1.10,iso))*(1.-smoothstep(.22,.62,width));
if(abs(castMode-.705)<.006){
    vec3 base=vec3(.024,.083,.125)+vec3(.085,.167,.211)*clamp(.43+.57*dot(geoN,normalize(vec3(-.72,.62,.54))),0.,1.);
    color=mix(color,mix(base,vec3(.383,.915,1.),pen),skin*smoothstep(-.04,.009,uv.x));
}
