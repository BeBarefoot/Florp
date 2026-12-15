import {BufferGeometry, Float32BufferAttribute} from "three";
import {itemBottom, type Item} from "./scene";

// Soft footprint approximation for substantial floor-standing pieces only.
// Omitting open-legged tables avoids painting a solid rectangle under the seats.
const grounded = new Set<Item["kind"]>([
  "bed","wardrobe","sofa","loveseat","chair","nightstand","bathtub","vanity",
  "toilet","fridge","fridge_2","fridge_4","island","cabinets","console_standing",
]);

export function furnitureContacts(objects:Item[],scale:number) {
  const positions:number[]=[],uv:number[]=[],indices:number[]=[];
  for(const item of objects){
    if(!grounded.has(item.kind)||itemBottom(item)!==0)continue;
    const angle=item.rotation*Math.PI/180,c=Math.cos(angle),s=Math.sin(angle);
    const start=positions.length/3;
    for(const [u,v] of [[0,0],[0,1],[1,1],[1,0]]){
      const x=(u-.5)*(item.width+.24), z=(v-.5)*(item.depth+.24);
      positions.push(item.position.x*scale+x*c-z*s,.002,item.position.y*scale+x*s+z*c);
      uv.push(u,v);
    }
    indices.push(start,start+1,start+2,start,start+2,start+3);
  }
  if(!indices.length)return null;
  const geometry=new BufferGeometry();
  geometry.setAttribute("position",new Float32BufferAttribute(positions,3));
  geometry.setAttribute("uv",new Float32BufferAttribute(uv,2));
  geometry.setIndex(indices);
  return geometry;
}
