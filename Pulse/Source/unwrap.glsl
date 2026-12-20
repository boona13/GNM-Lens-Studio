input_vec4 colorInput1;
output_vec3 displaced;
output_vec4 photo;
output_vec4 shift;
void main() {
    vec3 pos=system.getSurfacePositionCameraSpace();
    vec3 n=normalize(system.getSurfaceNormalCameraSpace());
    vec2 focal=colorInput1.xy;
    float z=max(1.,-pos.z);
    vec2 uv=pos.xy/z;
    // The Lens camera and atlas camera have the same optical centre.
    // Store the differential of perspective projection per mm along the normal.
    photo=vec4(.5+focal*uv+colorInput1.zw,dot(n,normalize(-pos)),1./z);
    shift=vec4(.1*focal*(n.xy+uv*n.z)/z,(fract(9.*system.getSurfaceUVCoord1())-.01)/.98);
    float depth=.38-.022*system.getSurfacePositionObjectSpace().z;
    vec4 world=system.getMatrixProjectionViewInverse()*vec4(shift.zw*2.-1.,depth,1.);
    displaced=world.xyz/world.w;
}
