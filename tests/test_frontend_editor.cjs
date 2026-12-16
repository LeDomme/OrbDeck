// Minimal DOM doubles exercise editor interactions without a browser.
const fs=require("node:fs");
const path=require("node:path");
async function checkEditorViews(source){
  const assert=(condition,message)=>{if(!condition)throw Error(message);};
  class Node {
    constructor(tag){this.tag=tag;this.children=[];this.parent=null;this.events={};this.attrs={};this._text="";this.className="";this.hidden=false;this.disabled=false;this.value="";this.classList={add:(v)=>{this.className+=" "+v;}};}
    get isConnected(){return this.tag==="root"||!!this.parent?.isConnected;}
    get textContent(){return this._text+this.children.map(c=>c.textContent).join("");}
    set textContent(value){this.replaceChildren();this._text=String(value);}
    get valueAsNumber(){return Number(this.value);}
    append(...nodes){for(const node of nodes){node.parent=this;this.children.push(node);}}
    replaceChildren(...nodes){for(const node of this.children)node.parent=null;this.children=[];this._text="";this.append(...nodes);}
    setAttribute(k,v){this.attrs[k]=String(v);}
    addEventListener(k,fn){this.events[k]=fn;}
    querySelectorAll(selector){const tags=selector.split(",");return this.all().filter(n=>tags.includes(n.tag));}
    all(){return [this,...this.children.flatMap(n=>n.all())];}
    async click(){assert(!this.disabled,"Clicked disabled "+this.textContent);await this.events.click?.();}
    async change(value){this.value=value;await this.events.change?.();}
    async input(value){this.value=value;await this.events.input?.();}
  }
  const doc={createElement:tag=>new Node(tag)};
  let confirm=true;
  const {OrbDeckEditor,duplicateApiSource}=new Function("HTMLElement","customElements","document","window",source+"\nreturn {OrbDeckEditor,duplicateApiSource};")(class {},{get:()=>true},doc,{confirm:()=>confirm});
  const editor=Object.create(OrbDeckEditor.prototype);
  editor.content=new Node("root");editor.status=(text,error)=>{editor.lastStatus={text,error};};
  const find=(tag,label)=>editor.content.all().find(n=>n.tag===tag&&n.textContent===label);
  const buttons=(label)=>find("button",label);
  const notice=()=>editor.content.all().find(n=>n.className.split(" ").includes("save-notice"));
  const headings=()=>editor.content.all().filter(n=>n.tag==="h2").map(n=>n.textContent).join("|");
  const field=(name,tag="input")=>{
    const label=editor.content.all().find(n=>n.tag==="label"&&n._text===name);
    assert(label,"Missing field "+name);
    const input=label.children.find(n=>n.tag===tag);
    assert(input,"Missing input "+name);return input;
  };
  const existing={id:"source-id",name:"API",url:"https://example.com/data",format:"json",interval:300,has_headers:true,status:"OK",fields:[{id:"field-id",name:"Value",type:"number",path:"value",unit:"W",value:42,entity_id:"sensor.orbdeck_api_value"}]};
  let snapshot={revision:"r1",sources:[existing]},saved=null,testResult={status:"OK",paths:[{path:"value",type:"number"}],values:[{name:"Value",value:42}]};
  editor.ws=async(type,data)=>{
    if(type==="sources/load")return snapshot;
    if(type==="sources/test")return testResult;
    if(type==="sources/save"){
      saved=data;
      const item={...existing,...data.source,id:"new-id",has_headers:false,fields:data.source.fields.map(f=>({...f,id:"new-field-id"}))};
      snapshot={revision:"r2",sources:[existing,item]};return snapshot;
    }
    throw Error("Unexpected request "+type);
  };
  await editor.openSourcesView();
  assert(headings()==="Data source|Connection settings|Sensor fields","Source cards differ");
  assert(buttons("Save source").disabled,"Clean draft can be saved");
  assert(editor.content.all().find(n=>n.className==="source-field-body").hidden,"Saved fields should be collapsed");
  assert(editor.content.all().some(n=>n.tag==="details"&&!n.open),"Header settings should be collapsed");
  assert(editor.content.all().some(n=>n.textContent==="42 W"),"Saved sensor value missing");
  await buttons("Edit").click();
  assert(!editor.content.all().find(n=>n.className==="source-field-body").hidden,"Edit did not expand field");
  await buttons("Test API").click();
  assert(headings().endsWith("Test response"),"Test preview missing");
  assert(notice().textContent==="API test successful."&&!notice().hidden,"Test feedback missing");
  await field("JSON field path").input("other");
  assert(!buttons("Save source").disabled,"Dirty save not enabled");
  assert(notice().hidden,"Stale feedback remains");
  assert(editor.content.all().find(n=>n.tag==="section"&&n.textContent.startsWith("Test response")).hidden,"Stale test result visible");
  confirm=false;
  await buttons("New source").click();
  assert(field("Source name").value==="API","Discard guard failed");
  confirm=true;
  testResult={status:"HTTP 500",paths:[],values:[]};
  await buttons("Test API").click();
  assert(notice().textContent==="HTTP 500"&&notice().className.includes("error"),"API failure not shown near save");
  await buttons("Duplicate source").click();
  assert(field("Source name").value==="API copy","Duplicate name incorrect");
  assert(field("HTTP headers","select").value==="clear","Duplicate retains headers");
  await buttons("Save source").click();
  assert(saved.source_id===null&&saved.source.fields[0].id===undefined&&saved.source.headers_mode==="clear","Duplicate reuses stored identity or credentials");
  assert(notice().textContent.startsWith("Source saved"),"Save feedback missing");
  assert(buttons("Save source").disabled,"Saved draft still dirty");
  const dup=duplicateApiSource({...existing,headers:{Authorization:"SECRET"},fields:existing.fields},["API copy","api copy 2"]);
  assert(dup.name==="API copy 3"&&!JSON.stringify(dup).includes("SECRET")&&!dup.fields[0].id,"Unsafe duplicate");
  editor.content.replaceChildren();
  let rotationSaved=null;
  let rotationSnapshot={revision:"r1",devices:[{id:"device",title:"OrbDeck",rotation_id:"rotation"},{id:"second",title:"Second OrbDeck",rotation_id:null}],rotations:[{id:"rotation",name:"Office",steps:[{scene_id:"__clock__",duration:5},{scene_id:"scene",duration:10}]}],scenes:[{id:"scene",name:"Office"}],clock_step:"__clock__",min_duration:5,max_duration:3600,max_steps:40};
  editor.ws=async(type,data)=>{
    if(type==="rotation/load")return rotationSnapshot;
    if(type==="rotation/save"){
      rotationSaved=data;
      const key=data.rotation_id||"copy";
      rotationSnapshot={...rotationSnapshot,revision:"r2",rotations:[...rotationSnapshot.rotations.filter(r=>r.id!==key),{id:key,name:data.name,steps:data.steps}]};
      return {...rotationSnapshot,rotation_id:key};
    }
    if(type==="rotation/delete"){
      rotationSnapshot={...rotationSnapshot,revision:"r4",rotations:rotationSnapshot.rotations.filter(r=>r.id!==data.rotation_id)};
      return rotationSnapshot;
    }
    throw Error("Unexpected request "+type);
  };
  await editor.openRotationView();
  assert(headings()==="Rotation|Scene playlist","Rotation cards differ");
  assert(buttons("Save rotation").disabled,"Clean rotation can be saved");
  assert(buttons("Delete rotation").disabled,"Assigned rotation deletable");
  await field("Seconds").input("1");
  await buttons("Save rotation").click();
  assert(notice().className.includes("error")&&rotationSaved===null,"Invalid duration accepted");
  await field("Seconds").input("20");
  await buttons("Save rotation").click();
  assert(rotationSaved.steps[0].duration===20&&rotationSaved.rotation_id==="rotation"&&rotationSaved.revision==="r1","Rotation save payload changed");
  assert(notice().textContent.startsWith("Rotation saved")&&buttons("Save rotation").disabled,"Rotation save feedback missing");
  await buttons("Duplicate rotation").click();
  assert(field("Rotation name").value==="Office copy","Copy name incorrect");
  await buttons("Save rotation").click();
  assert(rotationSaved.rotation_id===null&&rotationSaved.name==="Office copy","Copy overwrote original");
  assert(!buttons("Delete rotation").disabled,"Unassigned copy not deletable");
  await buttons("Delete rotation").click();
  assert(rotationSnapshot.rotations.length===1&&rotationSnapshot.rotations[0].id==="rotation","Wrong rotation deleted");
  editor.content.replaceChildren();editor.dirty=false;
  let backupApply=null,reviewCount=0;
  editor.ws=async(type,data)=>{
    if(type==="configuration/preview"){
      reviewCount++;
      return {token:"preview-"+reviewCount,scenes:[{name:"Office",action:"add"}],rotations:[],
        sources:[{name:"API",action:"add",requires_headers:true,url:"https://example.com/data",fields:["Value"]}],
        entities:[{from:"sensor.old",to:data.entities["sensor.old"]||"sensor.old",automatic:false,available:false},
          {from:"sensor.api",to:"sensor.orbdeck_api_field",automatic:true,available:true}],
        devices:[{id:"old",title:"Old device",target:data.devices.old??null,rotation:"No rotation",changes:false}],
        targets:[{id:"new",title:"New device"}]};
    }
    if(type==="configuration/apply"){backupApply=data;return {};}
    throw Error("Unexpected request "+type);
  };
  editor.openBackupView();
  assert(buttons("Import configuration").disabled,"Import allowed without preview");
  const file=editor.content.all().find(n=>n.tag==="input"&&n.type==="file");
  file.files=[{name:"orbdeck.json",size:20,text:async()=>"{test bundle}"}];
  await file.change("");
  assert(!buttons("Import configuration").disabled,"Valid preview not applicable");
  assert(field("sensor.api").disabled,"API mapping editable");
  await field("sensor.old").input("sensor.new");
  await field("Old device","select").change("new");
  assert(buttons("Import configuration").disabled,"Stale preview can be applied");
  await buttons("Review preview").click();
  confirm=false;await buttons("Import configuration").click();
  assert(!backupApply,"Import accepted without confirmation");
  confirm=true;await buttons("Import configuration").click();
  assert(backupApply.confirm&&backupApply.token==="preview-2"&&backupApply.entities["sensor.old"]==="sensor.new"&&backupApply.devices.old==="new","Wrong import payload");
  assert(buttons("Import configuration").disabled&&notice().textContent.startsWith("Configuration imported"),"Import feedback missing");
  return "Source/rotation/backup view smoke checks passed";
}
checkEditorViews(fs.readFileSync(path.join(__dirname,"../custom_components/orbdeck/frontend/editor.js"),"utf8")).then(console.log).catch(err=>{console.error(err);process.exitCode=1;});
