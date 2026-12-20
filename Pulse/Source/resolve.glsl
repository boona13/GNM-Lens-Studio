output_vec3 displaced;
output_vec4 shift;
void main(){
    shift=vec4(0.,0.,system.getSurfaceUVCoord0());
    vec4 plane=system.getMatrixProjectionViewInverse()*vec4(2.*shift.zw-1.,.4,1.);
    displaced=plane.xyz/plane.w;
}
