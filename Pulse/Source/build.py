from pathlib import Path as P
import textwrap,sys,re,uuid
D=P(__file__).resolve().parent
O=D/'build'
O.mkdir(exist_ok=True)
B=P(sys.argv[1])
def read(p):return (D/p).read_text()
def save(p,s):(O/p).write_text(s)
orig=(B/'Cerulean.graphShader').read_text()
n=[orig[orig.index(f'    Node{i}:'):orig.index(f'    Node{i+1}:') if i<4 else orig.index('  IsSubGraph0:')] for i in range(5)]
def graph(parts):return orig[:orig.index('    Node0:')]+''.join(parts)+orig[orig.index('  IsSubGraph0:'):]
t='          Variable: [0.0, 0.0, 0.0, 0.0]\n'
def wire(name,level,tex=False):
    return '        '+name+':\n'+('          ClassType2: TEXTURE_OBJECT_2D\n' if tex else '')+'          Connection0:\n            NodeLevelID: '+str(level)+'\n            PortID: '+('Texture\n' if tex else 'Output\n'+t)
def gen(node,shader,ins,outs,caption):
    x=node[:node.index('            input_')]+textwrap.indent(shader.rstrip()+'\n',' '*12)+node[node.index('        CustomCodeNodeAsset:'):]
    x=x[:x.index('        baseTexture:')]+ins+x[x.index('        ngs_Height:'):x.index('          String: 0.1.0')+len('          String: 0.1.0\n')]+outs+x[x.index('      PositionX:'):]
    return x.replace('Surface light',caption).replace('Skin displacement',caption)
def out(name):return '        '+name+':\n          IOType: 1\n'+t
world=n[4][n[4].rindex('        displaced:'):n[4].index('      PositionX:')]
pass3=n[3].replace('          Connection0:\n            NodeLevelID: 5\n            PortID: corrected\n','')
def interp(j,port):
    return f'''    Node{j}:
      DependencyIndex: {j}
      LevelID: {j+1}
      NodeCount: 0
      NodeType: 1
      Ports:
        Flat:
          Variable: false
        Type0:
          ItemIndex: 1
          ItemList: "auto : xyzw : rgba : xyz : rgb : xy : x"
        Input0:
          Connection0:
            NodeLevelID: 5
            PortID: {port}
{t}        Output:
          IOType: 1
{t}      PositionX: 90
      PositionY: {420+j*85}
      TemplateID: nodes_main_interpolate
      Title1: Interpolate
'''
def param(j,name,tex):
    return (n[0] if tex else n[1]).replace('Node'+str(int(not tex))+':','Node'+str(j)+':').replace('DependencyIndex: '+str(int(not tex)),'DependencyIndex: '+str(j)).replace('LevelID: '+str(2 if tex else 1),'LevelID: '+str(j+1)).replace('Base Tex' if tex else 'Base Color',name).replace('baseTex' if tex else 'baseColor',name).replace('PositionY: 54' if tex else 'PositionY: 176','PositionY: '+str(348+(j-5)*183)).replace('Variable: [1.0, 1.0, 1.0, 1.0]','Variable: [0.0, 0.0, 0.0, 0.0]')
momentFields=['pastTex','zoneA','zoneB','memoryMode']
momentInputs=''.join(wire(f,j+1,j==7) for j,f in enumerate(momentFields,7))
momentNodes=[param(j,f,j==7) for j,f in enumerate(momentFields,7)]
unwrap=graph(n[:2]+[gen(n[2],read('photo.glsl'),wire('baseTexture',2,True)+wire('photoPixel',6)+wire('shiftPixel',7)+momentInputs,out('result'),'Learn rest and expression'),pass3,gen(n[4],read('unwrap.glsl'),wire('colorInput1',1),world+out('photo')+out('shift'),'Project into rest pose'),interp(5,'photo'),interp(6,'shift')]+momentNodes)
save('Sample.graphShader',unwrap)
fields=['atlasA','atlasB','atlasC','coverage']
extra=[param(i,j,i!=8) for i,j in enumerate(fields,5)]
ins=''.join(wire(j,i+1,i!=8) for i,j in enumerate(fields,5))
frag=n[2].replace('vec2 grid = system.getSurfaceUVCoord1();','vec2 grid = unpackedGrid.xy;').replace('            output_vec4 result;', '            input_vec4 unpackedGrid;\n            output_vec4 result;').replace('        ngs_Height:',wire('unpackedGrid',12)+'        ngs_Height:')
res=graph([gen(n[2],read('stereo.glsl'),ins+wire('shiftPixel',11),out('result'),'Stereo consistency'),
           pass3,gen(n[4],read('resolve.glsl'),'',world+out('shift'),'Resolve plane'),*extra,interp(10,'shift')])
save('Resolve.graphShader',res)
frag=frag.replace('                result=vec4(mix(source,color,alpha)',"""                if(abs(castMode-.727)<.005){
                    float conf=smoothstep(.005,.45,unpackedGrid.w);
                    vec3 matte=mix(vec3(.08,.105,.17),vec3(.045,.40,.67),unpackedGrid.z);
                    matte=mix(matte,vec3(.28,1.,.76),conf);
                    color=mix(color,matte*(.6+.45*key),skinGuard);
                }
                result=vec4(mix(source,color,alpha)""")
frag=frag.replace('                result=vec4(mix(source,color,alpha)',textwrap.indent(read('look.glsl'),' '*16)+'                result=vec4(mix(source,color,alpha)')
extra=[param(5,'heightTex',True),param(6,'coverage',False),*momentNodes,interp(11,'wireCoords')]
ins=wire('heightTex',6,True)+wire('coverage',7)+momentInputs
vert=gen(n[4],read('vertex.glsl'),wire('baseTexture',2,True)+wire('colorInput1',1)+ins,out('wireCoords')+n[4][n[4].index('        corrected:'):n[4].index('      PositionX:')],'Multi-view displacement')
save('Cerulean.graphShader',graph(n[:2]+[frag,n[3],vert]+extra))
def ident(name):return str(uuid.uuid5(uuid.NAMESPACE_URL,'gnmfusion:'+name))
for file in ['Cerulean.mat.meta','Cerulean.mat','Cerulean.graphShader.meta','Scene.scene']:
    s=(B/file).read_text()
    if file=='Scene.scene':
        # The Studio-saved scene already binds every material and mesh.
        assert 'openingView: 17' in s and 'registration: !<reference.RenderMesh>' in s
        save(file,s)
    else:
        if file=='Cerulean.mat':
            tex=s[s.index('    baseTex:'):s.index('  Pass:')]
            val=s[s.index('    baseColor:'):s.index('    baseTex:')]
            props=tex.replace('baseTex:', 'pastTex:')+''.join(val.replace('baseColor:',m+':').replace('1.000000','0.000000') for m in momentFields[1:])
            s=s.replace('  Pass:',props+'  Pass:')
            extra=''.join(tex.replace('baseTex:',f+':') for f in fields[:3])+val.replace('baseColor:', 'coverage:').replace('1.000000','0.000000')
            save(file,s.replace('  Pass:',tex.replace('baseTex:', 'heightTex:')+val.replace('baseColor:', 'coverage:').replace('1.000000','0.000000')+'  Pass:'))
        save(file.replace('Cerulean','Sample'),re.sub('[0-9a-f]{8}-[0-9a-f-]{27,27}',lambda m:m[0] if m[0] in ['00000000-0000-0000-0000-000000000000','996c6f4e-b2ad-4117-9e3e-3db82e6e97f5'] else ident(m[0]),s).replace('TwoSided: false','TwoSided: true'))
for f in sorted(O.glob('Sample.*')):
    name=f.name.replace('Sample','Resolve')
    s=f.read_text()
    if name=='Resolve.graphShader':continue
    if name=='Resolve.mat':
        s=s[:s.index('    baseColor:')]+extra+s[s.index('  Pass:'):]
    save(name,re.sub('[0-9a-f]{8}-[0-9a-f-]{27,27}',lambda m:m[0] if m[0] in ['00000000-0000-0000-0000-000000000000','996c6f4e-b2ad-4117-9e3e-3db82e6e97f5'] else ident(m[0]),s))
def code(s):
    return (s.replace('GNM Micro |','GNM Pulse |').replace('tap for blue, moving light, facets, depth, morphs, grid, scalp, points, chrome or camera','tap for expression, history, rest and comparison views').replace('tap for blue, moving light, facets, depth, morphs, grid, scalp, points, chrome, camera','tap for expression, history, rest and comparison views').replace('//@input Asset.Material surface','//@input Asset.Material surface\n//@input Asset.RenderMesh registration\n//@input Asset.Material unwrap\n//@input Asset.Material resolve\n//@input bool multiView = true\n//@input bool continuous = true\n//@input float wrinkleGain = 1.0 {"widget":"slider","min":0,"max":1.5,"step":0.01}')
    .replace('vis.setBlendShapeWeight(', 'writeShape(').replace('vis.mesh=script.model;', 'var liveShapes={};\nfunction writeShape(key,w){liveShapes[key]=w;vis.setBlendShapeWeight(key,w);if(bank&&bank.history)bank.history.setBlendShapeWeight(key,w); }\nvis.mesh=script.model;')
    .replace('var map=[],',read('memory.js')+'\nmakeBank();\nvar map=[],')
    .replace('function loseFace(){','function loseFace(){\n    resetBank();')
    .replace('if(!head.isEnabledInHierarchy||!left','endWrite();\n    if(!head.isEnabledInHierarchy||!left')
    .replace('    place(eye,s);','    place(eye,s);\n    sampleBank();').replace('    view=next;','    view=next;\n    if(bank)bindBank();else script.surface.mainPass.coverage=new vec4(0,view===12?1:0,view===13?1:0,0);')
    .replace('view===5 ? .69','view===17 ? .555:view===16 ? .515:view===15 ? .54:view===13 ? .727:view===5 || view>=11 ? .69').replace('&&view!==10','&&view!==10&&view!==11&&view!==12&&view!==13&&view!==14&&view!==15&&view!==16&&view!==17')
    .replace('index<=10','index<=17').replace('[3,4,5,1,2,6,7,10,0,8,9]', '[3,4,17,1,2,11,7,10,0,8,9,13,6,12,5,16,14,15]')
    .replace('var goal=strength*u*u*(3-2*u);','''var goal=strength*u*u*(3-2*u);
        // Avoid etching procedural creases from a nonzero resting blendshape.
        if(bank&&bank.train){
            var f=bank.motion,side=name.slice(-1),a=bank.zoneA;
            var region=name==="sculpt_nose"?bank.zoneB.x:name==="sculpt_chin"?bank.zoneB.y:
                name==="sculpt_furrow"?Math.max(f.pinchr||0,f.pinchl||0):
                name.indexOf("brow")>=0?(f["lift"+side]||0):side==="l"?a.z:a.w;
            goal*=clamp(1.8*region,0,1);
        }''')
    .replace('openingView = 5','openingView = 17').replace('script.openingView:5','script.openingView:17')
    .replace('{"label":"Porcelain"', '{"label":"Midnight","value":17},{"label":"Expression map","value":15},{"label":"Rest support","value":16},{"label":"Rest detail","value":14},{"label":"Porcelain"')
    .replace('{"label":"Sculpt blue"','{"label":"Single frame","value":11},{"label":"Parallax only","value":12},{"label":"View support","value":13},{"label":"Sculpt blue"'))
for f in ['GNMLive.js','rig.js.txt']:
    if (B/f).exists():save(f,code((B/f).read_text()))
