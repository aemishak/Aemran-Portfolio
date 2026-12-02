import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
const [,, origPath, accPath, outPath] = process.argv;
await MeshoptDecoder.ready; await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.decoder':MeshoptDecoder,'meshopt.encoder':MeshoptEncoder});
const orig = await io.read(origPath), acc = await io.read(accPath);
const oroot=orig.getRoot(), aroot=acc.getRoot();
const oskin=oroot.listSkins()[0], askin=aroot.listSkins()[0];
const oj=oskin.listJoints().map(n=>n.getName()), aj=askin.listJoints().map(n=>n.getName());
const oI=oskin.getInverseBindMatrices(), aI=askin.getInverseBindMatrices();
// compare IBMs per joint name
let maxd=0; const remap=aj.map(n=>oj.indexOf(n));
if (remap.includes(-1)) throw new Error('joint missing '+aj[remap.indexOf(-1)]);
const m=new Array(16), q=new Array(16);
for (let i=0;i<aj.length;i++){ aI.getElement(i,m); oI.getElement(remap[i],q); for(let k=0;k<16;k++) maxd=Math.max(maxd,Math.abs(m[k]-q[k])); }
console.log('joints acc',aj.length,'orig',oj.length,'max IBM diff',maxd);
// mesh node transform of originals vs accessory
const omeshNode=oroot.listNodes().find(n=>n.getMesh()&&n.getSkin());
const ameshNode=aroot.listNodes().find(n=>n.getMesh()&&n.getSkin());
console.log('orig mesh node', omeshNode.getName(), omeshNode.getMatrix().map(x=>+x.toFixed(4)).join(','), 'parent', omeshNode.listParents().map(p=>p.propertyType+':'+(p.getName?.()??'')).join('|'));
console.log('acc mesh node', ameshNode.getName(), ameshNode.getMatrix().map(x=>+x.toFixed(4)).join(','));
if (!outPath) process.exit(0);
const { mat4, vec3 } = await import('gl-matrix');
const X=mat4.create(); { const A=aI.getElement(0,new Array(16)), O=oI.getElement(remap[0],new Array(16)); mat4.invert(X,O); mat4.multiply(X,X,A); }
console.log('bind-space remap', Array.from(X).map(v=>+v.toFixed(4)).join(' '));
// copy accessory mesh into original document
const { mergeDocuments } = await import('@gltf-transform/functions');
const origSkins=new Set(oroot.listSkins()); const origNodes=new Set(oroot.listNodes());
const map = mergeDocuments(orig, acc);
const newMeshNode = map.get(ameshNode);
const prim=newMeshNode.getMesh().listPrimitives()[0];
const J=prim.getAttribute('JOINTS_0'); const e=[0,0,0,0];
for (let i=0;i<J.getCount();i++){ J.getElement(i,e); J.setElement(i,e.map(x=>remap[x])); }
// re-home: same parent & skin as the original meshes
newMeshNode.setSkin(oskin);
for (const pr of newMeshNode.getMesh().listPrimitives()){
  const P=pr.getAttribute('POSITION'), Nn=pr.getAttribute('NORMAL'), Tg=pr.getAttribute('TANGENT'); const v=[0,0,0], t4=[0,0,0,0];
  for (let i=0;i<P.getCount();i++){ P.getElement(i,v); vec3.transformMat4(v,v,X); P.setElement(i,v); }
  const R=mat4.clone(X); R[12]=R[13]=R[14]=0;
  if (Nn) for (let i=0;i<Nn.getCount();i++){ Nn.getElement(i,v); vec3.transformMat4(v,v,R); vec3.normalize(v,v); Nn.setElement(i,v); }
  if (Tg) for (let i=0;i<Tg.getCount();i++){ Tg.getElement(i,t4); const d=[t4[0],t4[1],t4[2]]; vec3.transformMat4(d,d,R); vec3.normalize(d,d); Tg.setElement(i,[...d,t4[3]]); }
  const mn=[1e9,1e9,1e9], mx=[-1e9,-1e9,-1e9]; for (let i=0;i<P.getCount();i++){P.getElement(i,v); for(let k=0;k<3;k++){mn[k]=Math.min(mn[k],v[k]);mx[k]=Math.max(mx[k],v[k]);}}
  console.log('hijab bbox in original bind space', mn.map(x=>x.toFixed(2)), mx.map(x=>x.toFixed(2)));
}
{ const bp=oroot.listMeshes().find(m=>m.getName()==='Ch37_Body'||true); }
for (const p of newMeshNode.listParents()) if (p.propertyType==='Node'||p.propertyType==='Scene') p.removeChild(newMeshNode);
const parent=omeshNode.listParents().find(p=>p.propertyType==='Node'||p.propertyType==='Scene');
newMeshNode.setMatrix(omeshNode.getMatrix());
parent.addChild(newMeshNode);
// drop everything else that came from the accessory (its scene, armature copy, skin)
for (const s of oroot.listScenes()) if (s!==oroot.listScenes()[0]) s.dispose();
const keepNodes=new Set();
const walk=n=>{keepNodes.add(n); n.listChildren().forEach(walk)}; oroot.listScenes()[0].listChildren().forEach(walk);
for (const n of oroot.listNodes()) if(!keepNodes.has(n) && !origNodes.has(n) && n!==newMeshNode) n.dispose();
for (const s of oroot.listSkins()) if (!origSkins.has(s)) s.dispose();
oroot.setDefaultScene(oroot.listScenes()[0]);
for (const n of oroot.listNodes()) if (n.getMesh() && n.getName()==='Ch37_Hair'){ const P=n.getMesh().listPrimitives()[0].getAttribute('POSITION'); console.log('hair bbox', P.getMin([]).map(x=>x.toFixed(2)), P.getMax([]).map(x=>x.toFixed(2))); }
const { prune, dedup, unpartition } = await import('@gltf-transform/functions');
await orig.transform(prune({keepAttributes:true, keepLeaves:true}), dedup(), unpartition());
await io.write(outPath, orig);
console.log('written',outPath, 'nodes',oroot.listNodes().length,'meshes',oroot.listMeshes().length,'skins',oroot.listSkins().length, 'anims',oroot.listAnimations().length);
