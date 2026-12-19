"""Transfer the GLR image predictor to ONNX. Return the pre-unwarped XY/log variance."""
import numpy as np,sys,onnx
from pathlib import Path as P
from ai_edge_litert import schema_py_generated as S
from onnx import helper as h,numpy_helper as nh,TensorProto as T
g=S.ModelT.InitFromObj(S.Model.GetRootAsModel((P(__file__).resolve().parent / "weights/glr-v4/v4_0/tflite/glr_head_small/model.tflite").read_bytes(),0))
s=g.subgraphs[0]
nodes=[];ini=[];values={318:'rgb'}
names={i:k for k,i in vars(S.BuiltinOperator).items() if type(i)==int}
def shape(i):return s.tensors[i].shape.tolist()
def array(i):
 t=s.tensors[i]
 return np.frombuffer(g.buffers[t.buffer].data,np.float32 if t.type==0 else np.int32).reshape(shape(i))
def const(a):
 name='k'+str(len(ini));ini.append(nh.from_array(np.asarray(a),name));return name
def fun(op,*args,**kwargs):
 name='v'+str(len(nodes));nodes.append(h.make_node(op,list(args),[name],name=name,**kwargs));return name
def val(i):
 if i not in values:
  a=array(i)
  if a.ndim==4 and j<65:a=a.transpose(0,3,1,2)
  values[i]=const(a)
 return values[i]
def mat(i,transpose):
 if not transpose:return val(i)
 if i not in values:return const(array(i).swapaxes(-1,-2))
 ix=list(range(len(shape(i))));ix[-1],ix[-2]=ix[-2],ix[-1]
 return fun('Transpose',val(i),perm=ix)
def reshape(x,dims):return fun('Reshape',x,const(np.array(dims,np.int64)))
def mul(x,f):return fun('Mul',x,const(np.float32(f)))
for j,op in enumerate(s.operators):
 if j==0:continue
 kind=names[g.operatorCodes[op.opcodeIndex].builtinCode];a=op.builtinOptions
 I=list(op.inputs);o=op.outputs[0];u=I[0];x=val(u)
 if kind in ['CONV_2D','DEPTHWISE_CONV_2D']:
  group=1 if kind=='CONV_2D' else shape(u)[-1]
  w=array(I[1]).transpose((0,3,1,2) if group==1 else (3,0,1,2))
  p=0 if a.padding else max(0,(shape(o)[1]-1)*a.strideH+w.shape[2]-shape(u)[1])
  y=fun('Conv',x,const(w),val(I[2]),kernel_shape=list(w.shape[2:]),strides=[a.strideH,a.strideW],pads=[p//2]*2+[p-p//2]*2,group=group)
 elif kind in ('ADD','MUL','SUB'): y=fun(kind.title(),x,val(I[1]))
 elif kind=='RESHAPE':
  if u==382:x=fun('Transpose',x,perm=[0,2,3,1])
  y=reshape(x,shape(o))
 elif kind=='BATCH_MATMUL':y=fun('MatMul',mat(u,a.adjX),mat(I[1],a.adjY))
 elif kind=='TRANSPOSE':y=fun('Transpose',x,perm=array(I[1]).tolist())
 elif kind=='MEAN':y=fun('ReduceMean',x,axes=[int(k)%len(shape(u)) for k in array(I[1])],keepdims=int(a.keepDims))
 elif kind=='SOFTMAX':y=fun('Softmax',x,axis=len(shape(u))-1)
 elif kind=='FULLY_CONNECTED':
  y=fun('MatMul',x,const(array(I[1]).T))
  if len(I)>2 and I[2]>0:y=fun('Add',y,val(I[2]))
 elif kind=='RSQRT':y=fun('Reciprocal',fun('Sqrt',x))
 elif kind=='GELU':
  cub=fun('Mul',fun('Mul',x,x),x)
  q=fun('Tanh',mul(fun('Add',x,mul(cub,.044715)),.7978845608))
  y=mul(fun('Mul',x,fun('Add',q,const(np.float32(1)))),.5)
 elif kind=='CONCATENATION':y=fun('Concat',*[val(i) for i in I],axis=a.axis)
 else:raise RuntimeError((kind,o))
 if getattr(a,'fusedActivationFunction',0)==1:y=fun('Relu',y)
 values[o]=y
 if o==880:break
end=fun('Concat',val(880),val(879),axis=2)
end=reshape(end,[1,1,729,3]);nodes[-1].output[0]='points'
model=h.make_model(h.make_graph(nodes,'Google_GLR_head_v4',[h.make_tensor_value_info('rgb',T.FLOAT,[1,3,448,448])],[h.make_tensor_value_info('points',T.FLOAT,[1,1,729,3])],ini),opset_imports=[h.make_opsetid('',13)],ir_version=8)
onnx.checker.check_model(model);onnx.save(model,'glr.onnx')
