import {Color, DataTexture, LinearFilter} from "three";
import {nodeMap, openingEnds} from "./derive";
import type {PlanModel} from "./model";
import {contains} from "./scene";
import {tourLighting, type TourLighting} from "./tourLighting";

// Room-local diffuse bounce. The floor mesh clips the map at the actual
// perimeter and stair openings. No additional shadow cameras or geometry.
export function windowLightMaps(plan:PlanModel, scale:number, lighting:TourLighting){
  const result=new Map<string,DataTexture>();
  const nodes=nodeMap(plan);
  const windows=plan.openings.flatMap(o=>{
    if(o.kind!=="window"||o.status!=="confirmed")return [];
    const wall=plan.walls.find(w=>w.id===o.hostWallId);
    if(!wall?.exterior)return [];
    const ends=openingEnds(plan,o,nodes);
    if(!ends)return [];
    const [a,b]=ends, dx=b.x-a.x, dy=b.y-a.y, length=Math.hypot(dx,dy);
    if(!length)return [];
    return [{x:(a.x+b.x)/2,y:(a.y+b.y)/2,ux:dx/length,uy:dy/length,
      half:length*scale/2, inset:wall.thicknessPx/2+.08/scale,
      height:o.heightM,sill:o.sillM}];
  });
  if(!windows.length)return result;
  const light=tourLighting[lighting];
  const tint=new Color(light.sky).lerp(new Color(light.sun),light.intensity*.15);
  for(const room of plan.rooms){
    if(room.roomType==="balcony"||room.polygon.length<3)continue;
    const sources=windows.filter(w=>[-1,1].some(sign=>contains({
      x:w.x+sign*w.uy*w.inset,y:w.y-sign*w.ux*w.inset
    },room.polygon)));
    if(!sources.length)continue;
    const xs=room.polygon.map(p=>p.x),ys=room.polygon.map(p=>p.y);
    const left=Math.min(...xs),bottom=Math.max(...ys);
    const width=(Math.max(...xs)-left)*scale,depth=(bottom-Math.min(...ys))*scale;
    if(width<=0||depth<=0)continue;
    const n=64, pixels=new Uint8Array(n*n*4);
    for(let j=0;j<n;j++)for(let i=0;i<n;i++){
      let energy=0;
      for(const w of sources){
        const dx=(left-w.x)*scale+(i+.5)*width/n;
        const dz=(bottom-w.y)*scale-(j+.5)*depth/n;
        const side=Math.max(0,Math.abs(dx*w.ux+dz*w.uy)-w.half);
        const distance=Math.abs(dx*w.uy-dz*w.ux);
        const strength=Math.min(1,w.half*w.height)/(1+w.sill*.3);
        energy+=strength*Math.exp(-distance/1.65-side*side/(.22+.32*distance));
      }
      const value=255*Math.min(1,energy), k=4*(j*n+i);
      pixels[k]=value*tint.r; pixels[k+1]=value*tint.g; pixels[k+2]=value*tint.b; pixels[k+3]=255;
    }
    const map=new DataTexture(pixels,n,n);
    // ShapeGeometry UVs use metric X and negative plan Z.
    map.repeat.set(1/width,1/depth);
    map.offset.set(-left*scale/width,bottom*scale/depth);
    map.magFilter=map.minFilter=LinearFilter;
    map.needsUpdate=true;
    result.set(room.id,map);
  }
  return result;
}
