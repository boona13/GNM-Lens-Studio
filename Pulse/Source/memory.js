// Material-space keyframes. No CPU readback. One atlas pass on accepted
// frames only. A fixed budget of six targets, reused within a single track.
var bank=null;
function makeBank(){
    if(!script.resolve || !script.unwrap || script.multiView===false) return;
    var layer=LayerSet.makeUnique();
    var obj=global.scene.createSceneObject("GNM • Sample skin");
    obj.setParent(shell);obj.layer=layer;
    var patch=obj.createComponent("Component.RenderMeshVisual");
    patch.enabled=false;patch.mesh=script.model;patch.mainMaterial=script.unwrap;
    patch.blendShapesEnabled=true;patch.blendNormals=true;
    script.unwrap.mainPass.baseTex=script.video;
    // A two-triangle resolve pass avoids skinning the 60k mesh twice.
    var plane=global.scene.createSceneObject("GNM • Stereo solve");
    plane.setParent(script.cameraObject);
    plane.layer=layer;
    var quad=plane.createComponent("Component.RenderMeshVisual");
    quad.enabled=false;
    var b=new MeshBuilder([{name:"position",components:3},{name:"texture0",components:2}]);
    b.indexType=MeshIndexType.UInt16;b.topology=MeshTopology.Triangles;
    b.appendVerticesInterleaved([-1,-1,-2,0,0, 1,-1,-2,1,0, 1,1,-2,1,1, -1,1,-2,0,1]);
    b.appendIndices([0,1,2,0,2,3]);b.updateMesh();
    quad.mesh=b.getMesh();quad.mainMaterial=script.resolve;
    var o=global.scene.createSceneObject("GNM • Atlas capture");
    o.setParent(script.cameraObject);
    var lens=o.createComponent("Component.Camera");
    lens.enabled=false;lens.renderLayer=layer;lens.renderOrder=cam.renderOrder-3;
    lens.devicePropertyUsage=Camera.DeviceProperty.None;
    lens.aspect=1;lens.fov=1.5;lens.near=.1;lens.far=1000;
    var rt=[];
    for(var i=0;i<6;i++){
        var tex=global.scene.createRenderTargetTexture();
        tex.control.useScreenResolution=false;
        tex.control.resolution=new vec2(512,512);
        tex.control.clearColorOption=ClearColorOption.CustomColor;
        tex.control.clearColor=new vec4(.5,0,.5,.5);
        rt.push(tex);
    }
    bank={quad:quad,patch:patch,lens:lens,targets:rt,slots:[],last:null,reads:0,wait:0};
    setupHistory();
    resetBank();
}
function bindBank(){
    readMemory();
    var a=bank.slots,m=script.resolve.mainPass;
    m.atlasA=a[0]?bank.targets[0]:script.video;
    m.atlasB=a[1]?bank.targets[1]:script.video;
    m.atlasC=a[2]?bank.targets[2]:script.video;
    m.coverage=new vec4(a[0]?1:0,a[1]?1:0,a[2]?1:0,0);
    script.surface.mainPass.heightTex=bank.ready?bank.targets[3]:script.video;
    script.surface.mainPass.coverage=new vec4(bank.ready?1:0,view===12?1:0,view===13?1:0,view===11?0:1);
}
function endWrite(){
    if(bank&&bank.train)bank.train.memoryMode=new vec4(1,bank.frames?1:0,0,0);
    if(bank&&bank.lens.enabled){bank.lens.enabled=false;bank.patch.enabled=false;bank.quad.enabled=false;}
}
function resetBank(){
    if(!bank)return;
    endWrite();
    if(bank.train)bank.train.memoryMode=new vec4(1,0,0,0);
    bank.frames=0;bank.activeFrames=0;bank.peak=0;
    bank.floor={};bank.motion={};
    bank.zoneA=new vec4(0,0,0,0);bank.zoneB=new vec4(0,0,0,0);
    script.surface.mainPass.zoneA=bank.zoneA;script.surface.mainPass.zoneB=bank.zoneB;
    script.unwrap.mainPass.pastTex=script.video;
    script.unwrap.mainPass.memoryMode=new vec4(0,0,0,0);
    bank.ready=false; bank.pending=false;
    bank.slots=[null,null,null];bank.last=null;bank.reads=0;bank.wait=0;
    bindBank();
}
script.resetScan=resetBank;
script.getScan=function(){
    return {angles:bank?bank.slots.map(function(v){return v?Math.round(v.yaw*10)/10:null;}):[null,null,null],
            frames:bank?bank.frames:0, expressive:bank?bank.activeFrames:0,
            drive:bank?Math.round(100*bank.peak)/100:0, captures:bank?bank.reads:0, fused:!!(bank&&bank.ready)};
};
// Low quantile of raw activation estimated online per side. Clamp initial
// values so a wide smile at acquisition cannot become the rest reference.
function signals(){
    function val(k){return clamp(last[k]||0,0,1);}
    function onset(k,raw,limit,floor,range){
        var ref=bank.floor[k];
        if(ref===undefined)ref=Math.min(limit,raw);
        if(raw<ref)ref+=.072*(raw-ref);
        else ref=Math.min(limit,ref+.00018);
        bank.floor[k]=ref;
        var x=clamp((raw-ref-floor)/range,0,1);
        var old=bank.motion[k]||0;
        var level=old+(x-old)*(x>old ? .78 : .46);
        if(level<.022)level=0;
        bank.motion[k]=level;
        return level;
    }
    function top(s){
        var up=.62*val("outer_brow_raiser_"+s)+.38*val("inner_brow_raiser_"+s);
        return Math.max(onset("lift"+s,up,.44,.095,.34),onset("pinch"+s,val("brow_lowerer_"+s),.49,.102,.245));
    }
    function side(s){
        return Math.max(onset("smile"+s,val("lip_corner_puller_"+s),.26,.10,.48),
              onset("cheek"+s,.85*val("cheek_raiser_"+s)+.46*val("lid_tightener_"+s),.33,.11,.36),
              onset("dimple"+s,val("dimpler_"+s),.16,.09,.47));
    }
    var a=new vec4(top("l"),top("r"),side("l"),side("r"));
    var b=new vec4(onset("nose",.5*(val("nose_wrinkler_l")+val("nose_wrinkler_r")),.15,.072,.45),
      onset("chin",Math.max(val("chin_raiser_b"),.5*(val("lip_pucker_l")+val("lip_pucker_r"))),.15,.09,.47),
      onset("jaw",val("jaw_drop"),.11,.10,.57),clamp((Math.max(val("eyes_closed_l"),val("eyes_closed_r"))-.22)*2.1,0,1));
    bank.zoneA=a;bank.zoneB=b;
    bank.peak=Math.max(a.x,a.y,a.z,a.w,b.x,b.y,b.z);
    var s=script.surface.mainPass;
    s.zoneA=a;s.zoneB=b;
}
function readMemory(){
    var s=script.surface.mainPass;
    var use=bank.frames>0 && view!==11 && view!==12 && view!==13;
    s.pastTex=use?bank.targets[4]:script.video;
    var amount=typeof script.wrinkleGain==="number"?clamp(script.wrinkleGain,0,1.5):1;
    s.memoryMode=new vec4(use?1:0,view===14?0:amount,view===15?1:0,view===16?1:0);
}
function projectPatch(slot){
    var proj=cam.getProjectionMatrix(),m=script.unwrap.mainPass;
    m.baseColor=new vec4(.5*proj.column0.x,.5*proj.column1.y,-.5*proj.column2.x,-.5*proj.column2.y);
    m.zoneA=bank.zoneA;m.zoneB=bank.zoneB;
    m.memoryMode=new vec4(0,0,0,0);
    bank.patch.enabled=true;
    for(var name in liveShapes)bank.patch.setBlendShapeWeight(name,liveShapes[name]);
    bank.lens.renderTarget=bank.targets[slot];
    bank.lens.enabled=true;
}
function sampleBank(){
    if(!bank)return;
    if(!hasPoints||good<3||getTime()-lastGood>.23)return;
    signals();
    if(good<5)return;
    if(bank.pending){
        bank.lens.renderTarget=bank.targets[3];
        bank.quad.enabled=true;bank.lens.enabled=true;
        bank.ready=true;bank.pending=false;
        bindBank();
        return;
    }
    var c=tr.getInvertedWorldTransform().multiplyPoint(script.cameraObject.getTransform().getWorldPosition());
    var yaw=Math.atan2(c.x,c.z)*57.29578,pitch=Math.atan2(c.y,c.z)*57.29578;
    var now=getTime(),prev=bank.last,ref=tr.getWorldPosition();
    bank.last={yaw:yaw,pitch:pitch,at:now,p:ref};
    if(!prev||now-prev.at>.16||Math.abs(pitch)>25||Math.abs(yaw)>38)return;
    var motion=Math.sqrt(Math.pow(yaw-prev.yaw,2)+Math.pow(pitch-prev.pitch,2));
    var movement=ref.distance(prev.p);
    if(motion>4.4||movement>1.55)return;
    var slot=Math.abs(yaw)<8?0:(yaw<0?1:2);
    var zero=bank.slots[0],priorSlot=bank.slots[slot];
    var smile=.5*((last.lip_corner_puller_l||0)+(last.lip_corner_puller_r||0));
    var jaw=last.jaw_drop||0,blink=Math.max(last.eyes_closed_l||0,last.eyes_closed_r||0);
    var score=Math.abs(Math.abs(yaw)-(slot?23:0))+.19*Math.abs(pitch)+motion*1.2+2*blink+4*jaw+2*smile;
    var neutral=blink<.65&&jaw<.39&&smile<.58&&bank.peak<.29;
    var pair=slot?(zero&&Math.abs(zero.yaw-yaw)>=13&&Math.abs(yaw)>=16&&Math.abs(yaw)<=31&&
        Math.abs(pitch-zero.pitch)<13&&Math.abs(smile-zero.smile)<.34&&Math.abs(jaw-zero.jaw)<.26):
        !(bank.slots[1]||bank.slots[2]);
    if(now>=bank.wait&&neutral&&pair&&good>=7&&motion<3.6&&(!priorSlot||score<=priorSlot.score-(slot?5.5:4.0))){
        projectPatch(slot);
        bank.slots[slot]={score:score,yaw:yaw,pitch:pitch,smile:smile,jaw:jaw};
        bank.pending=!!(bank.slots[1]||bank.slots[2]);
        bank.reads++;bank.wait=now+.108;bindBank();
        if(script.diagnostics)print("GNM Pulse | anchor "+slot+" "+JSON.stringify(script.getScan()));
        return;
    }
    if(!bank.train||script.continuous===false)return;
    var quality=clamp(1.08-.092*motion-.16*movement-.013*Math.max(0,Math.abs(yaw)-18),.22,1);
    var m=bank.train,proj=cam.getProjectionMatrix();
    m.baseColor=new vec4(.5*proj.column0.x,.5*proj.column1.y,-.5*proj.column2.x,-.5*proj.column2.y);
    m.zoneA=bank.zoneA;m.zoneB=bank.zoneB;
    m.memoryMode=new vec4(1,bank.frames?1:0,quality,(bank.frames*.618033989)%1);
    bank.frames++;
    if(bank.peak>.34)bank.activeFrames++;
    if(bank.frames===1)readMemory();
    if(script.diagnostics&&bank.frames%48===0)print("GNM Pulse | history "+JSON.stringify(script.getScan()));
}
// Two fixed cameras, with a full-screen commit after the skin projection.
// No rebinding of camera destinations on the continuous path. The previous
// frame is always in a different render target from the one being written.
function setupHistory(){
    if(script.continuous===false)return;
    function pass(label,order,slot,mat,model,root){
        var layer=LayerSet.makeUnique(),obj=global.scene.createSceneObject(label);
        obj.setParent(script.cameraObject);
        var lens=obj.createComponent("Component.Camera");
        lens.renderLayer=layer;lens.renderOrder=cam.renderOrder+order;
        lens.devicePropertyUsage=Camera.DeviceProperty.None;
        lens.aspect=1;lens.fov=1.5;lens.near=.1;lens.far=1000;
        lens.renderTarget=bank.targets[slot];
        var geo=global.scene.createSceneObject(label+" surface");
        geo.setParent(root);geo.layer=layer;
        var v=geo.createComponent("Component.RenderMeshVisual");
        v.mesh=model;v.mainMaterial=mat;
        return v;
    }
    var mat=script.unwrap.clone();
    bank.train=mat.mainPass;
    bank.train.baseTex=script.video;bank.train.pastTex=bank.targets[5];
    bank.train.memoryMode=new vec4(1,0,0,0);
    bank.history=pass("GNM • Learn skin",-2,4,mat,script.registration||script.model,shell);
    bank.history.blendShapesEnabled=true;bank.history.blendNormals=true;
    for(var name in liveShapes)bank.history.setBlendShapeWeight(name,liveShapes[name]);
    var copy=script.resolve.clone(),m=copy.mainPass;
    m.atlasA=bank.targets[4];m.atlasB=script.video;m.atlasC=script.video;
    m.coverage=new vec4(0,0,0,1);
    bank.copy=pass("GNM • Commit",-1,5,copy,bank.quad.mesh,script.cameraObject);
}
