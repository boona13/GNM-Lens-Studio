import onnx,sys,os
import numpy as np
from onnx import helper as h,numpy_helper as nh
from pathlib import Path as P
m=onnx.load('glr.onnx')
nodes=[]
shapes={i.name:[j.dim_value for j in i.type.tensor_type.shape.dim] for i in onnx.shape_inference.infer_shapes(m).graph.value_info}
def change(x,shape,name):
 nodes.append(h.make_node('Reshape',[x,const(np.array(shape,np.int64))],[name],name=name))
 return name

def const(a):
 name='b'+str(len(m.graph.initializer));m.graph.initializer.append(nh.from_array(np.asarray(a),name));return name
for i,n in enumerate(m.graph.node):
 if n.op_type=='ReduceMean':
  old=shapes[n.input[0]]
  if len(old)==3:
   for attr in n.attribute:
    if attr.name=='keepdims':attr.i=1
   shapes[n.output[0]]=old[:-1]+[1]
shapes["points"]=[1,1,729,3]
def rank4(s):return [1]*(4-len(s))+s
for n in m.graph.node:
 if n.op_type=='Reshape':
  dest=rank4(shapes[n.output[0]])
  n.input[1]=const(np.array(dest,np.int64))
 if n.op_type in ['Concat','ReduceMean','Softmax']:
  for attr in n.attribute:
   if attr.name=='axis':attr.i+=4-len(shapes[n.input[0]])
   if attr.name=='axes':attr.ints[:]=[3]
   if attr.name=='keepdims':attr.i=1
for t in m.graph.initializer:
 if t.data_type==1 and len(t.dims)<4 and any(t.name in n.input and n.op_type in ('Add','Mul','Sub','Div') for n in m.graph.node):
  t.dims[:]=rank4(list(t.dims))
for n in m.graph.node:
 if n.op_type=='Conv':
  p=next(i for i in n.attribute if i.name=='pads')
  if list(p.ints)==[0,0,1,1]:
   p.ints[:]=[1]*4
   w=next(k for k in m.graph.initializer if k.name==n.input[1])
   w.CopyFrom(nh.from_array(np.pad(nh.to_array(w),((0,0),(0,0),(1,0),(1,0))),w.name))
   next(i for i in n.attribute if i.name=='kernel_shape').ints[:]=[4,4]
 if n.op_type=='MatMul' and n.input[1].startswith('k') and len(shapes[n.input[0]])>=2:
  w=nh.to_array(next(k for k in m.graph.initializer if k.name==n.input[1]))
  if w.ndim==3:
   z=n.output[0];x=n.input[0]
   nodes.append(h.make_node('ReduceMean',[x],[z+'avg'],axes=[2],keepdims=1,name=z+'avg'))
   nodes.append(h.make_node('Sub',[z+'avg',z+'avg'],[z+'zero'],name=z+'zero'))
   nodes.append(h.make_node('Transpose',[z+'zero'],[z+'T'],perm=[0,1,3,2],name=z+'T'))
   nodes.append(h.make_node('Add',[z+'T',const(w[None])],[z+'weight'],name=z+'weight'))
   n.input[1]=z+'weight'
  if w.ndim==2:
   out=n.output[0];x=n.input[0];total=int(np.prod(shapes[x][:-1]));ci,co=w.shape
   n.input[0]=change(x,[total,ci],out+'pre')
   n.output[0]=out+'mid';n.name=out+'mid';nodes.append(n)
   change(out+'mid',rank4(shapes[out]),out);continue
 if n.op_type=='Transpose':
  perm=n.attribute[0].ints
  if len(perm)<4:
   pad=4-len(perm);out=n.output[0];x=n.input[0]

   perm[:]=list(range(pad))+[i+pad for i in perm]

 nodes.append(n)
del m.graph.node[:];m.graph.node.extend(nodes)
onnx.save(m,'tmp.onnx');os.replace('tmp.onnx','GLR.onnx')
