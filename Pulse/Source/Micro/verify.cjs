// Functional checks against the generated script in a mock Lens host.
// Run with Node.js 20+ and a local GNMLive.js file. No real face data.
const fs = require('node:fs')
const vm = require('node:vm')
const path = require('node:path')
const assert = require('node:assert/strict')

const source = process.argv[2] || path.join(__dirname, '../Assets/GNMLive.js')
const events = {}, weights = {}
let time = 0
const component = {
  setBlendShapeWeight(name, value) {
    assert(Number.isFinite(value), name)
    weights[name] = value
  },
  setAttachmentPointType() {},
  onLandmarksUpdate: {add() {}},
  aspect: 1,
  build() {},
}
const host = {
  getComponent() { return component },
  createComponent() { return component },
  getTransform() {return {}},
  setParent() {},
  isEnabledInHierarchy: true
}
const script = {
  cameraObject: host,
  surface: {mainPass: {}},
  gain: 1, fitIdentity: true, size: 1, tapToCompare: true,
  face: {control: {onExpressionWeightsUpdate: {add() {}}}},
  crop: {control: {}},
  createEvent(name) {return {bind(fn) {events[name] = fn}}},
  getSceneObject() {return host},
}
const ctx = {
  print() {},
  script,
  global: {scene: {createSceneObject() {return host}}},
  getTime() {return time},
  getRealTimeNanos() {return 1e9*time},
  Rect: {create(...v) {return v}},
  vec2: function(x, y) {Object.assign(this, {x,y})},
  vec3: function(x, y, z) {Object.assign(this, {x,y,z})},
  vec4: function(x, y, z, w) {Object.assign(this, {x,y,z,w})},
  AttachmentPointType: {},
  MachineLearning: {InferenceMode: {}}
}
vm.runInNewContext(fs.readFileSync(source, 'utf8'), ctx, {filename: source})
assert.equal(ctx.K, 41)
assert.equal(ctx.correspondences.length, 729)
assert.equal(ctx.oralRig.features.length, 10)
assert.equal(ctx.oralRig.channels.length, 45)
assert.equal(ctx.oralRig.pairs.length, 7)

// Exercise the view order without building point buffers in the mock.
for (const expected of [6,7,10,9,8,0,3,1,4,2,5]) {
  events.TapEvent()
  assert.equal(ctx.view, expected)
  assert.equal(component.enabled, [0,3,4,5,6,7,8,9,10].includes(expected))
  assert.equal(script.surface.mainPass.baseColor.y, ([1,1,1,1,.25,.69,.83,.59,.69,.705,.65])[expected])
}
function position(m, ids) {
  const xyz = m.slice(1,4)
  for (let k=0; k<ids.length; k++) {
    for (let axis=0; axis<3; axis++) xyz[axis] += m[4+3*k+axis] * ids[k]
  }
  return xyz
}
function proj([x,y,z]) {
  const d=50-z
  return [.5+2.2*x/d, .5-2.2*y/d]
}
function warp(x) {
  return Math.abs(x)<=1 ? x : Math.sign(x)*(2-1/Math.abs(x))
}
function prediction(ids) {
  const q = new Float32Array(2187)
  ctx.correspondences.forEach((m,i) => {
    const uv=proj(position(m, ids))
    q[3*i]=warp(2*uv[0]-1)
    q[3*i+1]=warp(2*uv[1]-1)
    q[3*i+2]=-12
  })
  const f={
    x:.5,y:.5,w:1,h:1,
    proj:{p:[25,25,50],axis:[[2.2,0,0],[0,-2.2,0],[-.5,-.5,-1]],
          neck:Array(12).fill(0),weights:{},epoch:ctx.generation}
  }
  return [q,f]
}
function shapeError(target, ids) {
  let error=0
  for (const m of ctx.correspondences) {
    const expected=proj(position(m,target)), actual=proj(position(m,ids))
    error += (expected[0]-actual[0])**2+(expected[1]-actual[1])**2
  }
  return Math.sqrt(error/729)
}
let ratios=[]
for (let subject=1; subject<=4; subject++) {
  const truth = Array.from({length:24},(_,k) => .94*Math.cos(subject*(k+.5)))
  const frame = prediction(truth)
  for (let i=0;i<6;i++) {
    time += 1/15
    ctx.fit(...frame)
    ctx.drive({names:[],values:[]})
  }
  assert(script.isGLRTracking())
  const ids=script.getIdentity()
  assert.equal(ids.length,24)
  const clone=script.getIdentity()
  clone[0]=123
  assert.equal(script.getIdentity()[0],ids[0])
  assert(ids.every(v=>Number.isFinite(v)&&Math.abs(v)<=2.2))
  const ratio = shapeError(truth,ids)/shapeError(truth,[])
  assert(ratio<.82, 'synthetic projection ratio '+ratio)
  ratios.push(ratio)
  assert(script.getLandmark(1))
  assert.equal(script.getLandmark(729),null)
  // A result from the previous session must not activate the new face.
  events.FaceLostEvent()
  ctx.fit(...frame)
  assert.equal(script.getIdentity().length,0)
  assert(!script.isGLRTracking())
  for(let i=0;i<24;i++) assert.equal(weights[ctx.idName(i)],0)
}
const face = prediction(Array(24).fill(.45))
ctx.fit(...face)
script.fitIdentity=false
ctx.fit(...face)
assert.equal(script.getIdentity().length,0)
script.fitIdentity=true
// Check that overlap weights sum to one at any opening, including loss.
function step() {
  ctx.matchMouth()
  const sum=ctx.oralWeights.reduce((a,b)=>a+b,0)
  assert(Math.abs(sum-ctx.fittedAmount)<1e-6)
  assert(Math.abs(sum+weights.oral_jaw_drop/.8-1)<1e-6)
  assert(ctx.oralWeights.every(v=>v>=0&&v<=1))
}
ctx.last.jaw_drop=.8
for (const target of ctx.oralRig.features) {
  ctx.observation={values:target,jaw:0,at:time}
  for (let i=0;i<7;i++) step()
  assert(ctx.fittedAmount>.88)
}
ctx.prior.lip_pucker_l=.98
for(let i=0;i<6;i++)step()
assert(ctx.fittedAmount<.002)
ctx.prior.lip_pucker_l=0
step()
time+=.6
for(let i=0;i<6;i++)step()
assert(ctx.fittedAmount<.002)
ctx.observation=null
step()
assert.equal(ctx.fittedAmount,0)
// Reject the prior shape on a jump between two same-sized face crops.
events.FaceLostEvent()
ctx.net.runImmediate=()=>{}
ctx.projectFrame=()=>({epoch:ctx.generation})
ctx.ready=true
function crop(x) {
  const p=Array.from({length:75},()=>({x,y:.5}))
  p[0].x=x-.115
  p[16].x=x+.115
  p[8].y=.65
  p[71].y=.36
  ctx.points=p
  ctx.running=false
  ctx.schedule(null,1,null)
}
crop(.2)
const first=prediction(Array(24).fill(-.5))
ctx.fit(...first)
assert.equal(script.getIdentity().length,24)
crop(.21)
assert.equal(script.getIdentity().length,24)
crop(.80)
assert.equal(script.getIdentity().length,0)
ctx.fit(...first)
assert.equal(script.getIdentity().length,0)
ctx.fit(...prediction(Array(24).fill(.5)))
assert.equal(script.getIdentity().length,24)
ctx.ready=false
time+=.7
ctx.schedule(null,1,null)
assert.equal(script.getIdentity().length,0)
assert(!script.isGLRTracking())
console.log('Pass: crop continuity, subject hand-off and inference expiry')
console.log('Pass: synthetic shape residual fractions',ratios.map(r=>r.toFixed(3)).join(', '))
console.log('Pass: reset, stale predictions, identity toggle, mouth blending, view order')
// Project a known alternating +/- displacement onto the same landmarks from
// several angles. Both directions and the session boundary matter here.
function testRelief(sign) {
  events.FaceLostEvent()
  const truth=Array.from({length:ctx.reliefN},(_,k)=>sign*.67*Math.cos(2.10*k))
  let est
  for(let i=0;i<54;i++){
    const [q,f]=prediction([])
    const yaw=.56*Math.sin(i*.16), c=Math.cos(yaw),s=Math.sin(yaw)
    f.proj.axis=[[2.2*c+.5*s,.5*s,s],[0,-2.2,0],[2.2*s-.5*c,-.5*c,-c]]
    ctx.correspondences.forEach((m,j)=>{
      const u=ctx.reliefMap[j],xyz=position(m,[])
      if(u){
        let d=0
        for(let k=3;k<u.length;k+=2)d+=u[k+1]*truth[u[k]]
        for(let k=0;k<3;k++)xyz[k]+=ctx.reliefLimit*d*u[k]
      }
      const [x,y,z]=xyz, uv=proj([x*c+z*s,y,-x*s+z*c])
      q[3*j]=warp(2*uv[0]-1);q[3*j+1]=warp(2*uv[1]-1)
    })
    time+=1/15
    ctx.fit(q,f)
    est=script.getReliefWeights()
    assert(est.every(x=>Number.isFinite(x)&&Math.abs(x)<=1))
  }
  const ratio=Math.sqrt(truth.reduce((r,v,k)=>r+(v-est[k])**2,0)/truth.reduce((r,v)=>r+v*v,0))
  console.log('Synthetic displacement coefficient RMS error relative to no local fit',ratio.toFixed(3))
  assert(ratio<.80)
  script.setView(0)
  assert(truth.every((v,k)=>weights['relief'+k]===0))
  script.setView(8)
  assert(truth.every((v,k)=>weights['relief'+k]===est[k]))
  assert.equal(script.surface.mainPass.baseColor.z,0)
  script.setView(5)
  const cpy=script.getReliefWeights()
  cpy.fill(99)
  assert(script.getReliefWeights().every(v=>Math.abs(v)<=1))
  script.fitIdentity=false
  ctx.fit(...prediction([]))
  assert(script.getReliefWeights().every(v=>v===0))
  script.fitIdentity=true
  ctx.fit(...prediction(Array(24).fill(.4)))
  events.FaceLostEvent()
  assert(script.getReliefWeights().every(v=>v===0))
  assert(truth.every((v,k)=>weights['relief'+k]===0))
}
testRelief(1)
testRelief(-1)
console.log('Pass: signed local fit, view isolation, identity switch and reset')

for (const [input,want] of [[-.1,0],[.37,.37],[2,.70],[NaN,.56],[undefined,.56]]) {
  script.microDepthMm=input
  for (const id of [4,5,6,7,9,10,0,1,2,3,8]){
    script.setView(id)
    assert(Math.abs(script.getMicroDepthMm()-(id<4||id===8?0:want))<1e-7)
  }
}
script.setView(5)
for(const invalid of [-1,11,'5',.25,NaN]){script.setView(invalid);assert.equal(script.getView(),5)}
console.log('Pass: vertex displacement depth limit, 11 views and invalid input')
