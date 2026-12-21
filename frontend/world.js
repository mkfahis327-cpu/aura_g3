import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
const stage=document.querySelector("#stage");
const scene=new THREE.Scene(); scene.background=new THREE.Color(0x080b13);
const camera=new THREE.PerspectiveCamera(55,stage.clientWidth/stage.clientHeight,0.1,1000);
camera.position.set(9,8,12);
const renderer=new THREE.WebGLRenderer({antialias:true}); renderer.setPixelRatio(Math.min(devicePixelRatio,2)); renderer.setSize(stage.clientWidth,stage.clientHeight); stage.appendChild(renderer.domElement);
const controls=new OrbitControls(camera,renderer.domElement); controls.enableDamping=true;
scene.add(new THREE.HemisphereLight(0xb8d5ff,0x182033,2));
const key=new THREE.DirectionalLight(0xffffff,2.2); key.position.set(6,10,5); scene.add(key);
const grid=new THREE.GridHelper(30,30,0x52617b,0x263247); scene.add(grid);
scene.add(new THREE.AxesHelper(3));
const entitiesGroup=new THREE.Group(); scene.add(entitiesGroup);
function addEntity(entity){
 const color=new THREE.Color().setHSL((entity.kind.length*0.13)%1,0.65,0.58);
 const mesh=new THREE.Mesh(new THREE.SphereGeometry(0.22,20,16),new THREE.MeshStandardMaterial({color,roughness:0.42,metalness:0.15}));
 mesh.position.set(entity.x,entity.y,entity.z); mesh.userData.label=entity.label; entitiesGroup.add(mesh);
 const stem=new THREE.Mesh(new THREE.CylinderGeometry(0.012,0.012,0.55),new THREE.MeshBasicMaterial({color:0x8799b8}));
 stem.position.set(entity.x,entity.y-0.34,entity.z); entitiesGroup.add(stem);
}
async function refresh(){
 try{
  const response=await fetch("/api/world/entities"); if(!response.ok)throw new Error("API returned "+response.status);
  const data=await response.json(); entitiesGroup.clear(); data.entities.forEach(addEntity);
  document.querySelector("#world-count").textContent=data.count+" tracked entities";
  document.querySelector("#world-status").textContent="Updated from persistent SQLite world state";
 }catch(error){document.querySelector("#world-status").textContent="Could not load world entities: "+error.message;document.querySelector("#world-status").classList.add("world-error");}
}
function animate(){requestAnimationFrame(animate);controls.update();renderer.render(scene,camera);}
window.addEventListener("resize",()=>{camera.aspect=stage.clientWidth/stage.clientHeight;camera.updateProjectionMatrix();renderer.setSize(stage.clientWidth,stage.clientHeight);});
refresh();animate();setInterval(refresh,10000);
