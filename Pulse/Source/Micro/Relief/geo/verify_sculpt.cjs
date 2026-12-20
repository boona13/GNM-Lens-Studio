// Unit test the sculpt block in isolation from the Lens host.
const fs = require('node:fs')
const vm = require('node:vm')
const path = require('node:path')
const assert = require('node:assert/strict')
const file = process.argv[2] || path.join(__dirname,'sculpt.js.txt')
const code = fs.readFileSync(file,'utf8')
const start = code.indexOf('var sculptState=')
const end = code.indexOf('function drive(w){',start)
assert(start >= 0)
let time=0
const weights={}
const ctx = {
    getTime() {return time},
    script:{},
    last:{},
    view:0,
    oralWeights:[],
    clamp:(x,a,b)=>Math.max(a,Math.min(b,x)),
    vis:{
        setBlendShapeWeight(name,v){
            assert(v>=0 && v<=1.4 && Number.isFinite(v))
            weights[name]=v
        }
    }
}
vm.runInNewContext(code.slice(start,end<0?undefined:end),ctx)
const {updateSculpt, clearSculpt}=ctx
function step(immediate=false){time+=1/30;updateSculpt(immediate)}
function silent(){assert(Object.values(weights).every(v=>v===0))}
ctx.last.outer_brow_raiser_l=1
ctx.last.inner_brow_raiser_l=1
for (const view of [0,1,2,3]) {
    ctx.view=view
    step(true)
    silent()
}
for (const view of [4,5,6,7,8]) {
    ctx.view=view
    step(true)
    assert(weights.sculpt_brow_l===1&&!weights.sculpt_brow_r)
    ctx.view=0
    step(true)
    silent()
}
ctx.view=8
ctx.last={lip_corner_puller_r:1,cheek_raiser_r:1}
step(true)
assert(weights.sculpt_smile_r===1&&!weights.sculpt_smile_l)
assert(weights.sculpt_eye_r===1&&!weights.sculpt_eye_l)
assert(weights.sculpt_cheek_r===1&&!weights.sculpt_cheek_l)
ctx.last={}
step()
assert(weights.sculpt_smile_r>0&&weights.sculpt_smile_r<1)
for(let i=0;i<20;i++)step()
silent()
ctx.last={nose_wrinkler_r:1,nose_wrinkler_l:1,brow_lowerer_l:1,brow_lowerer_r:1,chin_raiser_b:1}
step(true)
for (const name of ['sculpt_chin','sculpt_nose','sculpt_furrow'])assert.equal(weights[name],1)
ctx.script.sculptStrength=0
step()
silent()
ctx.script.sculptStrength=5
step()
assert.equal(weights.sculpt_nose,1.4)
clearSculpt()
silent()
console.log('Pass: views 0–8, left/right, strength and clamp, release smoothing, loss reset')
