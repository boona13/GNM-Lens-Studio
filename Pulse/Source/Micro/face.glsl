// Light the rasterized positions directly in Facets mode. Elsewhere use
// mostly interpolated vertex normals, plus a little geometric normal.
vec3 samplePos=system.getSurfacePositionCameraSpace();
vec3 geoN=cross(dFdx(samplePos),dFdy(samplePos));
geoN *= inversesqrt(max(1.e-18,dot(geoN,geoN)));
if(dot(geoN,n)<0.)geoN=-geoN;
float skinGuard=skin*smoothstep(.018,.035,uv.x)*(1.-smoothstep(.054,.155,uv.x))*smoothstep(.65,.995,neck);
skinGuard*=1.-smoothstep(.4805,.499,vertical);
float facet=1.-step(.009,abs(castMode-.65));
float driven=castEnabled;
n=normalize(mix(n,geoN,mix(.21*skinGuard,skin,facet)*driven));
