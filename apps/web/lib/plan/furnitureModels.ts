import {BoxGeometry, BufferGeometry, DataTexture, LinearFilter, LinearMipmapLinearFilter, CylinderGeometry, DoubleSide, Float32BufferAttribute, LatheGeometry, MeshStandardMaterial,
  RepeatWrapping, SphereGeometry, SRGBColorSpace, Vector2} from "three";
import {RoundedBoxGeometry} from "three/addons/geometries/RoundedBoxGeometry.js";
import {homePresets, type HomePreset} from "./homePresets";
import {diningSeats} from "./furnitureCatalog";
import {itemBottom, type Item} from "./scene";

const palette = {
  oak: ["#aa774e",.63,0,"grain"], walnut:["#644530",.58,0,"grain"], black:["#252927",.58,.12],
  sage:["#747d68",.85,0,"weave"], linen:["#eee5d8",.9,0,"weave"], rust:["#ad6f55",.86,0,"weave"],
  rug:["#cab495",.95,0,"weave"], edge:["#b7a487",.96,0,"weave"], cream:["#e7e1d5",.53,0],
  ceramic:["#f0f0e9",.24,0], stone:["#b1a89a",.41,0], steel:["#aeb3b3",.34,.52],
  chrome:["#b4bfbd",.24,.63], glass:["#abdce0",.19,0], screen:["#171e21",.22,0],
  soil:["#46372b",1,0], pot:["#b97558",.79,0], leaf:["#64815b",.72,0], twig:["#596d47",.76,0],
  vantage_green:["#174d43",.24,.68], smoked_glass:["#182831",.17,.26],
  headlamp:["#edf5ff",.21,.1], tail_lamp:["#e22341",.25,.08],
} as const;
export type FurnitureFinish = keyof typeof palette;
export const furnitureColor = (finish: FurnitureFinish) => palette[finish][0];
type Shape = "box" | "soft" | "pillow" | "upholstered" | "sphere" | "tube" | "bowl" | "pot" |
  "vantageBody" | "vantageCabin" | "vantageRoof" | "vantageGrille" | "wheel";
type XYZ = [number,number,number];
type Part = {position:XYZ;size:XYZ;finish:FurnitureFinish;shape:Shape;turn?:XYZ};

// Profiles run from the tail to the nose. The local X axis follows the
// long axis of the detected car footprint.
function coachwork(profiles:[number,number,number,number,number][]) {
  const positions=profiles.flatMap(([x,halfWidth,sill,shoulder,crest])=>[
    [sill,-.76],[sill,-.91],[shoulder,-1],[crest,-.73],[crest,.73],[shoulder,1],[sill,.91],[sill,.76],
  ].flatMap(([y,z])=>[x,y-.5,z*halfWidth]));
  const indices:number[]=[];
  for(let station=0;station<profiles.length-1;station++)for(let edge=0;edge<8;edge++){
    const a=station*8+edge,b=station*8+(edge+1)%8;
    indices.push(a,b,a+8,b,b+8,a+8);
  }
  const tail=(profiles.length-1)*8;
  for(let i=1;i<7;i++)indices.push(0,i+1,i,tail,tail+i,tail+i+1);
  const geometry=new BufferGeometry();
  geometry.setAttribute("position",new Float32BufferAttribute(positions,3));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return geometry;
}

const geometries = {
  box:()=>new BoxGeometry(1,1,1),
  soft:()=>new RoundedBoxGeometry(1,1,1,2,.055),
  pillow:()=>new RoundedBoxGeometry(1,1,1,4,.36),
  upholstered:()=>new RoundedBoxGeometry(1,1,1,2,.15),
  sphere:()=>new SphereGeometry(.5,16,10),
  tube:()=>new CylinderGeometry(.5,.5,1,20),
  wheel:()=>new CylinderGeometry(.5,.5,1,32).rotateX(Math.PI/2),
  bowl:()=>new LatheGeometry([[0,-.5],[.19,-.5],[.36,-.40],[.48,-.15],[.5,.35],[.49,.48],
    [.44,.5],[.41,.39],[.40,.1],[.30,-.26],[.16,-.36],[0,-.36]].map(([x,y])=>new Vector2(x,y)),32),
  pot:()=>new CylinderGeometry(.5,.35,1,20),
  vantageBody:()=>coachwork([
    [-.50,.32,.21,.49,.56],[-.475,.43,.16,.53,.62],[-.405,.47,.16,.58,.63],
    [-.369,.485,.23,.59,.64],[-.340,.49,.41,.60,.64],[-.295,.496,.48,.61,.65],
    [-.25,.488,.41,.59,.64],[-.22,.466,.23,.57,.63],[-.195,.455,.16,.54,.62],
    [-.09,.437,.15,.49,.60],[.10,.435,.15,.48,.60],[.20,.459,.16,.53,.63],
    [.226,.473,.23,.55,.64],[.247,.479,.4,.56,.64],[.29,.484,.48,.57,.64],
    [.336,.478,.4,.55,.62],[.363,.466,.23,.52,.59],[.396,.449,.16,.49,.56],
    [.465,.41,.14,.44,.52],[.491,.35,.145,.40,.49],[.50,.27,.18,.36,.455],
  ]),
  vantageCabin:()=>coachwork([
    [-.355,.27,.596,.617,.625],[-.275,.347,.601,.68,.74],[-.202,.357,.608,.738,.88],
    [-.14,.344,.618,.77,.965],[-.045,.33,.616,.78,.979],[.026,.322,.615,.75,.946],
    [.101,.33,.617,.68,.823],[.174,.343,.604,.625,.639],
  ]),
  vantageRoof:()=>coachwork([
    [-.145,.256,.948,.956,.977],[-.115,.271,.955,.974,.991],[-.047,.266,.957,.980,1],
    [.012,.255,.945,.972,.985],[.038,.239,.925,.943,.956],
  ]),
  vantageGrille:()=>coachwork([[-.5,.40,0,.14,.72],[-.28,.49,.09,.18,.95],
    [.3,.46,.09,.18,.95],[.5,.35,.29,.45,.68]]),
} satisfies Record<Shape,()=>import("three").BufferGeometry>;

function materialMap(style:"weave"|"grain"){
  const pixels=new Uint8ClampedArray(128*128*4);
  for(let y=0;y<128;y++)for(let x=0;x<128;x++){
    const noise=((x*271+y*313+x*y*37)%41)/41-.5;
    const tone=style==="weave"?232+noise*18+((x^y)&1)*12:
      226+14*Math.sin(y*Math.PI/8+Math.sin(x*Math.PI/32)*.7)+7*Math.cos(y*Math.PI/2)+noise*10;
    pixels.set([tone,tone,tone,255],4*(y*128+x));
  }
  const texture=new DataTexture(new Uint8Array(pixels.buffer),128,128);
  texture.flipY=true;
  texture.generateMipmaps=true;
  texture.magFilter=LinearFilter;
  texture.minFilter=LinearMipmapLinearFilter;
  texture.needsUpdate=true;
  texture.wrapS=texture.wrapT=RepeatWrapping;
  texture.repeat.set(2,2);
  texture.colorSpace=SRGBColorSpace;
  texture.anisotropy=4;
  return texture;
}

export function makeFurnitureResources(designPreset?:HomePreset|null, detail=false){
  const preset = designPreset ? homePresets[designPreset] : undefined;
  const shapes=new Map<Shape,import("three").BufferGeometry>();
  const materials=new Map<FurnitureFinish,MeshStandardMaterial>();
  const maps=new Map<"weave"|"grain",DataTexture>();
  return {
    geometry(shape:Shape){
      let geometry=shapes.get(shape);
      if(!geometry){geometry=geometries[shape]();shapes.set(shape,geometry);}
      return geometry;
    },
    material(finish:FurnitureFinish,environment:import("three").Texture|null=null){
      let material=materials.get(finish);
      if(!material){
        const [base,roughness,metalness,style]=palette[finish];
        const color = !preset ? base : finish==="oak"||finish==="walnut" ? preset.timber :
          finish==="sage"||finish==="linen"||finish==="rust"||finish==="rug" ? preset.fabric :
          finish==="chrome"||finish==="steel" ? preset.metal :
          finish==="stone"||finish==="cream" ? preset.stone : base;
        let map=style?maps.get(style):undefined;
        if(style&&!map){map=materialMap(style);maps.set(style,map);}
        material=new MeshStandardMaterial({color,roughness,metalness,map:map??null,
          // Reuse the grain/weave luminance for small-scale relief. Bump mapping
          // perturbs normals only, keeping measured silhouettes unchanged.
          ...(detail&&map?{bumpMap:map,bumpScale:style==="grain"?.003:.006}:{}),
          ...(finish==="glass"?{transparent:true,opacity:.22,side:DoubleSide,depthWrite:false}:{})});
        materials.set(finish,material);
      }
      if(material.envMap!==environment){
        material.envMap=environment;
        material.envMapIntensity=.30;
        material.needsUpdate=true;
      }
      return material;
    },
    dispose(){
      shapes.forEach(geometry=>geometry.dispose());
      materials.forEach(material=>material.dispose());
      maps.forEach(texture=>texture.dispose());
    },
  };
}

export function furnitureParts(o:Item, designPreset?:HomePreset|null):Part[]{
  const parts:Part[]=[];
  const boutique = designPreset === "hotel";
  const country = designPreset === "country" || designPreset === "mediterranean";
  const add=(x:number,y:number,z:number,w:number,h:number,d:number,finish:FurnitureFinish,shape:Shape="soft",turn?:XYZ)=>{
    parts.push({position:[x*o.width,y*o.height+itemBottom(o),z*o.depth],
      size:[w*o.width,h*o.height,d*o.depth],finish,shape,turn});
  };
  const legs=(x:number,z:number,top:number,finish:FurnitureFinish="walnut",width=.055,depth=.08)=>{
    for(const sx of [-x,x])for(const sz of [-z,z])add(sx,top/2,sz,width,top,depth,finish);
  };
  const chair=(x:number,z:number,w:number,d:number,front:number,outdoor:boolean,side=false)=>{
    const frame=outdoor?"black":"walnut";
    const offset=(u:number,v:number)=>side?[x+v*front,z+u]:[x+u,z+v*front];
    const piece=(u:number,y:number,v:number,a:number,h:number,b:number,finish:FurnitureFinish,shape?:Shape)=>{
      const [px,pz]=offset(u,v);
      add(px,y,pz,side?b:a,h,side?a:b,finish,shape);
    };
    for(const u of [-.37,.37])for(const v of [-.37,.37])piece(u*w,.25,v*d,w*.09,.5,d*.09,frame);
    piece(0,.52,0,w,.09,d,outdoor?"sage":"linen","upholstered");
    for(const u of [-.36,.36])piece(u*w,.74,-d*.43,w*.08,.48,d*.085,frame);
    piece(0,.88,-d*.42,w,.21,d*.14,outdoor?"oak":"walnut");
  };
  const cabinet=(finish:FurnitureFinish,panels:number,bodyBottom:number,bodyTop:number,stoneTop:boolean,top=1)=>{
    const bodyHeight=bodyTop-bodyBottom;
    const mid=(bodyBottom+bodyTop)/2;
    add(0,mid,-.02,.98,bodyHeight,.94,finish);
    for(let i=0;i<panels;i++){
      const x=(i+.5)/panels-.5;
      add(x,mid,.468,.96/panels,bodyHeight*.94,.057,finish);
      add(x,bodyTop-bodyHeight*.20,.48,.28/panels,Math.min(.024,.02/o.height),.039,"black");
    }
    add(0,(bodyTop+top)/2,0,1,top-bodyTop,1,stoneTop?"stone":finish);
  };
  const tap=(x:number,y:number,z:number)=>{
    add(x,y+.04,z,.04,.20,.044,"chrome","tube");
    add(x,y+.12,z+.065,.039,.026,.18,"chrome");
    add(x,y+.09,z+.14,.036,.065,.041,"chrome","tube");
  };

  if(Object.hasOwn(diningSeats,o.kind)){
    const seats=diningSeats[o.kind as keyof typeof diningSeats];
    const outdoor=o.kind==="patio_set";
    const endSeats=seats!==4;
    const tableW=endSeats?.67:.97;
    const tableD=.49;
    add(0,.852,0,tableW,.061,tableD,outdoor?"oak":"walnut");
    legs(tableW*.42,tableD*.38,.83,outdoor?"black":"walnut",.028,.037);
    const count=seats===8?3:2;
    const seatW=endSeats?.175:.26;
    for(let i=0;i<count;i++)for(const front of [-1,1]){
      chair((i-(count-1)/2)*tableW/(count+.28),-.365*front,seatW,.27,front,outdoor);
    }
    if(endSeats)for(const front of [-1,1])chair(-.414*front,0,.26,.172,front,outdoor,true);
    return parts;
  }

  switch(o.kind){
    case "car":
      add(0,.5,0,1,1,1,"vantage_green","vantageBody");
      add(0,.5,0,1,1,1,"smoked_glass","vantageCabin");
      add(0,.5,0,1,1,1,"vantage_green","vantageRoof");
      add(.491,.273,0,.021,.29,.61,"black","vantageGrille");
      add(.478,.141,0,.042,.036,.74,"screen");
      add(-.489,.186,0,.022,.092,.68,"screen");
      add(-.475,.53,0,.021,.022,.77,"tail_lamp");
      add(.441,.503,0,.022,.011,.048,"chrome");
      for(const side of [-1,1]){
        add(.43,.484,.366*side,.113,.025,.125,"headlamp","soft",[0,.36*side,0]);
        add(-.473,.52,.398*side,.036,.022,.103,"tail_lamp","soft",[0,.6*side,0]);
        add(.126,.66,.427*side,.047,.042,.14,"vantage_green","soft",[0,.20*side,0]);
        add(.135,.53,.442*side,.082,.026,.014,"screen");
        add(-.031,.546,.442*side,.052,.01,.014,"vantage_green");
        for(const offset of [.265,.34])add(-.493,.173,offset*side,.028,.035,.028,"chrome","tube",[0,0,Math.PI/2]);
        for(const x of [-.295,.29]){
          add(x,.247,.413*side,.151,.494,.146,"black","wheel");
          add(x,.247,.486*side,.114,.371,.016,"screen","wheel");
          add(x,.247,.495*side,.036,.118,.008,"chrome","wheel");
          for(let i=0;i<10;i++){
            const angle=i*Math.PI/5;
            add(x+.035*Math.cos(angle),.247+.115*Math.sin(angle),.497*side,
              .057,.018,.008,"chrome","box",[0,0,angle]);
          }
        }
      }
      break;
    case "tree":
      add(0,.32,0,.09,.64,.09,"walnut","tube");
      add(0,.70,0,.70,.56,.76,"leaf","sphere");
      add(-.24,.69,.08,.51,.45,.56,"twig","sphere");
      add(.23,.76,-.09,.53,.46,.56,"leaf","sphere");
      add(.03,.85,-.06,.50,.30,.49,"sage","sphere");
      break;
    case "cooktop":
      add(0,.5,0,1,1,1,"screen");
      for(const x of [-.23,.23])for(const z of [-.22,.22]){
        add(x,1,z,.31,.1,.34,"steel","tube");
        add(x,1.06,z,.25,.1,.28,"black","tube");
      }
      break;
    case "bar_stools":
      for(const x of [-.375,-.125,.125,.375]){
        add(x,.035,0,.17,.07,.76,"steel","tube");
        add(x,.34,0,.023,.62,.11,"steel","tube");
        add(x,.50,.17,.12,.045,.13,"chrome");
        add(x,.69,0,.21,.11,.96,"oak","upholstered");
        add(x,.84,-.39,.20,.32,.16,"walnut","upholstered");
      }
      break;
    case "sofa":case "loveseat":case "chair": {
      const count=o.kind==="chair"?1:o.kind==="loveseat"?2:3;
      const fabric=o.kind==="chair"?"rust":"sage";
      legs(.40,.36,.14,boutique?"chrome":"walnut");
      add(0,.33,0,.99,.41,.99,fabric,"upholstered");
      add(0,.68,-.395,.98,.63,.21,fabric,"upholstered");
      if(boutique){
        add(0,.22,.01,.96,.028,.96,"chrome");
        add(0,.222,.48,.94,.026,.035,"chrome");
      }
      if(country) add(0,.245,.45,.93,.075,.06,"oak");
      for(const x of [-.441,.441])add(x,.52,.055,.118,.53,.88,fabric,"upholstered");
      for(let i=0;i<count;i++){
        const x=((i+.5)/count-.5)*.77;
        add(x,.561,.088,.754/count,.19,.80,fabric,"upholstered");
        add(x,.747,-.273,.754/count,.494,.22,fabric,"upholstered",[-.14,0,0]);
      }
      if(count>1)add(.254,.73,-.19,.17,.31,.16,"linen","upholstered",[-.23,0,.13]);
      if(boutique&&count>1)add(-.27,.73,-.17,.18,.33,.17,"linen","upholstered",[-.26,0,-.19]);
      break;
    }
    case "bed": {
      legs(.42,.39,.16);
      add(0,.245,.008,1,.27,.984,"oak");
      add(0,.59,-.473,1,.82,.054,"oak");
      const w=(o.mattressWidth??o.width*.95)/o.width,d=(o.mattressDepth??o.depth*.94)/o.depth;
      add(0,.48,.018,w,.24,d,"linen","upholstered");
      // Keep soft goods relative to the actual mattress, not the outer frame.
      const at=(fraction:number)=>.018+d*fraction;
      const panels=boutique?5:2;
      for(let i=0;i<panels;i++){
        add(((i+.5)/panels-.5)*.96,.79,-.438,.945/panels,.35,.035,
          boutique?"sage":"linen","upholstered");
      }
      add(0,.615,at(.128),w*.99,.074,d*.73,"sage","upholstered");
      add(0,.66,at(-.195),w*.985,.043,d*.09,"linen","upholstered");
      add(0,.659,at(.324),w,.053,d*.255,country?"rust":"linen","upholstered");
      add(0,.686,at(.25),w*.99,.024,d*.055,country?"linen":"rust","soft");
      const pillows=w*o.width<1.25?1:2;
      for(let i=0;i<pillows;i++){
        const x=((i+.5)/pillows-.5)*w*.94;
        add(x,.665,at(-.352),w*.86/pillows,.155,d*.20,"linen","pillow");
        if(boutique)add(x,.718,at(-.265),w*.59/pillows,.17,d*.105,"rust","pillow");
      }
      break;
    }
    case "table":case "coffee_table":
      legs(.407,.377,.93);
      add(0,.954,0,1,.092,1,"oak");
      if(o.kind==="coffee_table")add(0,.295,0,.85,.061,.81,"walnut");
      break;
    case "rug":
      add(0,.42,0,1,.84,1,"edge","upholstered");
      add(0,.66,0,.91,.68,.911,"rug","upholstered");
      break;
    case "wardrobe": {
      const doors=Math.max(2,Math.min(8,Math.round(o.width/.55)));
      add(0,.035,0,.94,.07,.88,"walnut");
      add(0,.52,-.035,1,.96,.93,"oak");
      for(let i=0;i<doors;i++){
        const x=(i+.5)/doors-.5;
        add(x,.52,.455,.984/doors,.953,.05,"oak","box");
        const side=i%2===0?1:-1;
        add(x+side*.38/doors,.48,.489,Math.min(.05/doors,.018/o.width),
          Math.min(.34,.52/o.height),.022,boutique?"chrome":"black","soft");
      }
      break;
    }
    case "nightstand":case "console_floating":case "console_standing":
      if(o.kind!=="console_floating")legs(.39,.32,.25);
      cabinet("oak",o.kind==="nightstand"?2:3,o.kind==="console_floating"?0:.22,.94,false);
      break;
    case "island":case "cabinets":
      add(0,.051,-.039,.92,.102,.80,"walnut");
      cabinet(o.kind==="island"?"oak":"cream",3,.09,.934,true);
      if(boutique&&o.kind==="island"){
        for(const x of [-.475,.475])add(x,.5,0,.05,.94,1,"stone");
        add(0,.102,.473,.88,.018,.015,"chrome");
      }
      if(country) for(const x of [-.325,0,.325]){
        add(x,.52,.499,.24,.65,.016,"oak");
        add(x,.52,.505,.185,.55,.020,"cream");
      }
      break;
    case "fridge":case "fridge_2":case "fridge_4": {
      add(0,.501,-.042,.98,.978,.905,"black");
      const rows=o.kind==="fridge_4"?[[.744,.493],[.255,.479]]:[[.658,.676],[.16,.303]];
      const columns=o.kind==="fridge_4"?[-.252,.252]:[0];
      for(const [y,h] of rows)for(const x of columns){
        add(x,y,.441,columns.length===1?1:.488,h,.116,"steel");
        const handle=columns.length===1?-.37:x*.34;
        add(handle,y+.017,.478,.036,h*.49,.039,"black");
      }
      break;
    }
    case "tv":
      add(0,.5,-.20,1,1,.6,"black");
      add(0,.5,.105,.974,.956,.12,"screen");
      add(0,.023,.107,.028,.009,.13,"steel");
      break;
    case "toilet":
      add(0,.22,.12,.66,.44,.57,"ceramic","upholstered");
      add(0,.49,.121,.98,.39,.753,"ceramic","bowl");
      add(0,.73,-.318,.88,.51,.35,"ceramic");
      add(0,.992,-.316,.14,.012,.12,"chrome","tube");
      break;
    case "shower":
      add(0,.019,0,1,.038,1,"stone");
      add(-.479,.515,0,.032,.956,.97,"glass","box");
      add(0,.515,-.479,.94,.956,.032,"glass","box");
      for(const [x,z] of [[-.48,-.48],[-.48,.48],[.48,-.48]])add(x,.51,z,.035,.98,.035,"chrome");
      add(-.334,.612,-.429,.03,.56,.032,"chrome","tube");
      add(-.334,.896,-.332,.038,.022,.214,"chrome");
      add(-.334,.884,-.216,.21,.025,.21,"chrome","tube");
      add(0,.04,.09,.126,.003,.126,"chrome","tube");
      break;
    case "bathtub":
      add(0,.5,-.02,1,1,.96,"ceramic","bowl");
      tap(.27,.785,.4);
      break;
    case "sink":case "vanity":
      if(o.kind==="vanity")cabinet("oak",2,.06,.68,true,.74);
      else add(0,.358,-.02,.34,.716,.48,"ceramic","pot");
      add(0,.86,.026,1,.28,.95,"ceramic","bowl");
      tap(0,.846,-.33);
      break;
    case "lounge":
      legs(.37,.35,.43,"black");
      add(0,.45,0,1,.10,.97,"oak");
      add(0,.524,.158,.89,.09,.656,"linen","upholstered");
      add(0,.724,-.301,.89,.092,.44,"linen","upholstered",[.35,0,0]);
      break;
    case "planter":
      add(0,.195,0,.96,.39,.96,"pot","pot");
      add(0,.39,0,.84,.025,.84,"soil","tube");
      for(let i=0;i<9;i++){
        const angle=i*2.4,r=i===0?0:.28+i%3*.052;
        const x=Math.cos(angle)*r,z=Math.sin(angle)*r;
        add(x*.45,.527,z*.45,.037,.28,.037,"twig","tube",[z*.45,0,-x*.45]);
        add(x,.64+(i%4)*.06,z,.22,.31,.22,i%2?"leaf":"twig","sphere",[z,0,-x]);
      }
      break;
    case "grill":
      legs(.4,.32,.68,"black");
      add(0,.25,0,.8,.055,.81,"steel");
      add(0,.73,0,.99,.26,1,"black");
      add(0,.886,-.03,.94,.223,.91,"steel","upholstered");
      add(0,.856,.455,.53,.048,.091,"black");
      for(const x of [-.23,0,.23])add(x,.71,.493,.07,.066,.024,"steel");
      break;
    case "parasol":
      add(0,.036,0,.19,.072,.19,"stone","tube");
      add(0,.49,0,.023,.94,.023,"walnut","tube");
      add(0,.925,0,1,.15,1,"linen","sphere");
      break;
  }
  return parts;
}
