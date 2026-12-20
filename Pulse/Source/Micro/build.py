from pathlib import Path as P
import sys, os, textwrap
d=P(__file__).resolve().parent
base=P(sys.argv[1]) if len(sys.argv)>1 else d/'Relief/build'
out=d/'build'
out.mkdir(exist_ok=True)
orig=(base/'Cerulean.graphShader').read_text()
node=orig[orig.index('    Node2:'):orig.index('    Node3:')]
node=node[:node.index('            input_texture_2d')]+textwrap.indent((d/'vertex.glsl').read_text(),' '*12)+node[node.index('        CustomCodeNodeAsset:'):]
node=node.replace('Node2:', 'Node4:').replace('DependencyIndex: 2','DependencyIndex: 4').replace('      LevelID: 0','      LevelID: 5').replace('Stage:\n          ItemIndex: 1','Stage:\n          ItemIndex: 0').replace('        result:', '        displaced:').replace('PositionY: 91','PositionY: 589')
node=node.replace('displaced:\n          IOType: 1\n          Variable: [0.0, 0.0, 0.0, 0.0]', 'displaced:\n          IOType: 1\n          Variable: [0.0, 0.0, 0.0]')
node=node.replace('        displaced:', '        corrected:\n          IOType: 1\n          Variable: [0.0, 0.0, 0.0]\n        displaced:')
orig=orig.replace('        WorldNormal:\n','        WorldNormal:\n          Connection0:\n            NodeLevelID: 5\n            PortID: corrected\n')
s=orig.replace('  IsSubGraph0:',node+'  IsSubGraph0:').replace('        WorldPosition:\n','        WorldPosition:\n          Connection0:\n            NodeLevelID: 5\n            PortID: displaced\n')
s=s.replace('                vec3 light =',textwrap.indent((d/'face.glsl').read_text(),' '*16)+'                vec3 light =')
# The old fragment micro-normal and contrast filter is deliberately absent.
s=s[:s.index('                float coarseLight =')] + s[s.index('                // Light the rasterized'):]
s=s.replace('                result=vec4(mix(source,color,alpha)',textwrap.indent((d/'depth.glsl').read_text(),' '*16)+'                result=vec4(mix(source,color,alpha)')
s=s.replace('chalk*=1.+.78*reliefOcclusion+coarseLight;','').replace('color*=(1.+.70*reliefOcclusion+coarseLight)*(1.-.05*lip);','color*=1.-.05*lip;')
s=s.replace('color *= .93+.125*lum;','color *= mix(.93+.125*lum,1.,driven);')
s=s.replace('            // Keep all high frequency work on the GPU. Cost is local to visible face fragments.','            // The vertex stage owns all fine height estimation.')
s=s.replace('Title1: Custom Code','Title1: Surface light',1).replace('String: Custom Code','String: Surface light',1).replace('Title1: Custom Code','Title1: Skin displacement').replace('String: Custom Code','String: Skin displacement')
(out/'Cerulean.graphShader').write_text(s)
def runtime(s):
  s=s.replace('GNM Relief |','GNM Micro |').replace('view===8 ? .69:1','view===8 ? .69:view===9 ? .705:view===10 ? .65:1')
  s=s.replace('&&view!==8','&&view!==8&&view!==9&&view!==10').replace('index<=8','index<=10').replace('[3,4,5,1,2,6,7,8,0]','[3,4,5,1,2,6,7,10,0,8,9]')
  s=s.replace('{"label":"Geometry only","value":8}', '{"label":"Facets","value":10},{"label":"Depth contours","value":9},{"label":"Morphs only","value":8}')
  s=s.replace('//@input float reliefStrength = 0.80 {"widget":"slider","min":0,"max":1.5','//@input float microDepthMm = 0.56 {"widget":"slider","min":0,"max":0.7')
  s=s.replace('var strength=typeof script.reliefStrength==="number"?clamp(script.reliefStrength,0,1.5):.80;', 'var strength=typeof script.microDepthMm==="number"&&isFinite(script.microDepthMm)?clamp(script.microDepthMm/.70,0,1):.80;')
  s=s.replace('tap for relief views, geometry, baseline, points, chrome or camera','tap for blue, moving light, facets, depth, morphs, grid, scalp, points, chrome, camera')
  s=s.replace('script.getView=function(){return view;};','script.getView=function(){return view;};\nscript.getMicroDepthMm=function(){return view<4||view===8?0:.70*script.surface.mainPass.baseColor.z;};')
  return s
(out/'GNMLive.js').write_text(runtime((base/'GNMLive.js').read_text()))
if (base/'rig.js.txt').exists():
  (out/'rig.js.txt').write_text(runtime((base/'rig.js.txt').read_text()))
