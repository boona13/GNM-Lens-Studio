from pathlib import Path as P
import os,sys,shutil
D=P(__file__).resolve().parent
S=P(sys.argv[1]) if len(sys.argv)>1 else D/'Adaptive'
B=D/'build'
B.mkdir(exist_ok=True)
base=S/'Assets'
src=(base/'Cerulean.graphShader').read_text()
def add(anchor,file):
 global src
 i=src.index('                '+anchor)
 src=src[:i]+''.join('                '+s+'\n' for s in (D/file).read_text().splitlines())+src[i:]
add('vec3 light =','detail.glsl')
add('result=vec4(mix(source,color,alpha)','finish.glsl')
src=src.replace('skin*.155*wire','skin*mix(.155,.055,castEnabled)*wire')
(B/'Cerulean.graphShader').write_text(src)
geo=D/'local'
assert (geo/'GNMLive.js').exists()
shutil.copyfile(geo/'GNM.glb',B/'GNM.glb')
def adapt(t):
 def rep(a,b):
  nonlocal t
  assert a in t,a
  t=t.replace(a,b)
 rep('//@input Asset.MLAsset landmarks','''//@input int openingView = 5 {"widget":"combobox","values":[{"label":"Porcelain","value":5},{"label":"Sculpt blue","value":6},{"label":"Moving light","value":7},{"label":"Geometry only","value":8},{"label":"Original grid","value":0}]}
//@input float localFit = 1.0 {"widget":"slider","min":0,"max":1,"step":0.01}
//@input float reliefStrength = 0.80 {"widget":"slider","min":0,"max":1.5,"step":0.01}
//@input float sculptStrength = 1.0 {"widget":"slider","min":0,"max":1.4,"step":0.01}
//@input Asset.MLAsset landmarks''')
 rep('function lighting(cm,force){','''function castLight(open) {
    var code=view===4?.25:view===5?.69:view===6?.83:view===7?.59:view===8?.69:1;
    var strength=typeof script.reliefStrength==="number"?clamp(script.reliefStrength,0,1.5):.80;
    if(view===8)strength=0;
    script.surface.mainPass.baseColor=new vec4(open,code,strength,view===3?.84:1);
}
function lighting(cm,force){'''.replace('?.',' ? .'))
 rep('script.surface.mainPass.baseColor=new vec4(f,view===4 ? .25 : 1,1,view===3 ? .84 : 1);','castLight(f);')
 rep('script.surface.mainPass.baseColor=new vec4(Math.max(0,oralLight),view===4 ? .25 : 1,1,view===3 ? .84 : 1);','castLight(Math.max(0,oralLight));')
 rep('vis.enabled=view===0||view===3||view===4;', 'vis.enabled=view===0||view>=3;')
 rep('if(script.tapToCompare)setView([3,4,0,1,2][view]);','if(script.tapToCompare)setView([3,4,5,1,2,6,7,8,0][view]);')
 rep('if(index===0||index===1||index===2||index===3||index===4)setView(index);','if(Number.isInteger(index)&&index>=0&&index<=8)setView(index);')
 rep('script.getVisual=function(){return vis;};','''script.getVisual=function(){return vis;};
script.getView=function(){return view;};
setView(typeof script.openingView==="number"?script.openingView:5);''')
 rep('GNM Adaptive | ','GNM Relief | ')
 rep('tap for scalp, landmarks, chrome, camera, hairline','tap for relief views, geometry, baseline, points, chrome or camera')
 return t
(B/'GNMLive.js').write_text(adapt((geo/'GNMLive.js').read_text()))
(B/'rig.js.txt').write_text(adapt(((geo if geo!=base else S/'Conversion')/'rig.js.txt').read_text()))
