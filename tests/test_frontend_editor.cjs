// Minimal DOM doubles exercise editor interactions without a browser.
const fs=require("node:fs");
const path=require("node:path");
async function checkEditorViews(source){
  const assert=(condition,message)=>{if(!condition)throw Error(message);};
  let hit=null,focused=null;
  const eventTarget=()=>({events:{},addEventListener(k,fn){this.events[k]=fn;},removeEventListener(k,fn){if(this.events[k]===fn)delete this.events[k];}});
  class Node {
    constructor(tag){
      this.tag=tag;this.children=[];this.parent=null;this.events={};this.attrs={};this._text="";this.className="";this.hidden=false;this.disabled=false;this.value="";this.style={};
      this.classList={add:v=>this.classList.toggle(v,true),remove:v=>this.classList.toggle(v,false),toggle:(v,on)=>{
        const classes=new Set(this.className.split(" ").filter(Boolean));if(on)classes.add(v);else classes.delete(v);this.className=[...classes].join(" ");
      }};
      this.ownerDocument=doc;
    }
    get options(){return this.all().filter(n=>n.tag==="option");}
    getRootNode(){return this.parent?this.parent.getRootNode():this;}
    elementFromPoint(){return hit;}
    contains(node){return this.all().includes(node);}
    setPointerCapture(id){this.captured=id;}
    hasPointerCapture(id){return this.captured===id;}
    releasePointerCapture(id){if(this.captured===id)this.captured=null;}
    focus(){focused=this;}
    getContext(){return this.ctx??=( {fillStyle:"",calls:[],fillRect(...rect){this.calls.push([this.fillStyle,...rect]);}} );}
    pointer(type,props={}){this.events[type]?.({isPrimary:true,button:0,pointerId:1,pointerType:"mouse",clientX:0,clientY:0,preventDefault(){},...props});}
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
  const doc={...eventTarget(),defaultView:eventTarget(),createElement:tag=>new Node(tag)};
  let confirm=true,selectorAvailable=true;
  const {OrbDeckEditor,duplicateApiSource,fresh,SCENE_TEMPLATES,templateSceneDraft,newTemplateSetup,sceneFile}=new Function("HTMLElement","customElements","document","window",source+"\nreturn {OrbDeckEditor,duplicateApiSource,fresh,SCENE_TEMPLATES,templateSceneDraft,newTemplateSetup,sceneFile};")(class {},{get:name=>name==="ha-selector"?selectorAvailable:true},doc,{confirm:()=>confirm});
  const editor=Object.create(OrbDeckEditor.prototype);
  editor.content=new Node("root");editor.status=(text,error)=>{editor.lastStatus={text,error};};
  const find=(tag,label)=>editor.content.all().find(n=>n.tag===tag&&n.textContent===label);
  const buttons=(label)=>find("button",label);
  const notice=()=>editor.content.all().find(n=>n.className.split(" ").includes("save-notice"));
  const headings=()=>editor.content.all().filter(n=>n.tag==="h2").map(n=>n.textContent).join("|");
  const byClass=name=>editor.content.all().filter(n=>n.className.split(" ").includes(name));
  const grips=()=>byClass("reorder-handle");
  const gesture=(from,to,{pointerType="mouse",cancel=null,pointerId=1}={})=>{
    const handle=grips()[from],props={pointerType,pointerId};
    hit=to;handle.pointer("pointerdown",props);handle.pointer("pointermove",{...props,clientX:30});
    if(to&&to!==handle.parent&&to!==handle.parent?.parent){
      assert(byClass("reorder-source").length===1&&byClass("reorder-target").length===1,"Drag target/source not highlighted");
    }
    if(cancel==="escape")doc.events.keydown?.({key:"Escape",preventDefault(){}});
    else if(cancel==="blur")doc.defaultView.events.blur?.();
    else if(cancel)handle.pointer(cancel,props);
    handle.pointer("pointerup",{...props,clientX:30});
    assert(handle.captured==null&&!doc.events.keydown&&!doc.defaultView.events.blur,"Pointer capture/listeners leaked");
    assert(!byClass("reorder-source").length&&!byClass("reorder-target").length,"Drag styling leaked");
  };
  const field=(name,tag="input")=>{
    const label=editor.content.all().find(n=>n.tag==="label"&&n._text===name);
    assert(label,"Missing field "+name);
    const input=label.children.find(n=>n.tag===tag);
    assert(input,"Missing input "+name);return input;
  };
  // Scene preview drag and keyboard actions operate only on the current draft.
  editor.view="scenes";editor.busy=false;editor._hass={states:{},config:{time_zone:"UTC"}};
  editor.unitModes=new Map();editor.numericOnly=new Map();
  editor.previewHistory={clear(){},values(){return [];},source(){return "No history";}};
  editor.weatherPreview={clear(){},state(slot,state){return state;}};
  editor.calendarPreview={clear(){}};
  let savedScene=null,sceneWrites=0,sceneRevision="scene-r1",failSceneSave=false;
  let scene={id:"scene-a",name:"Test scene",slots:Object.fromEntries([1,2,3,4,5].map(i=>[i,{...fresh(),empty_mode:"custom",empty_text:"ORB "+i,color:i===1?"red":"teal",threshold_rules:[{threshold:i,color:"blue"}]}]))};
  let extraScenes=[];
  editor.ws=async(type,data)=>{
    if(type==="load")return {revision:sceneRevision,scenes:[scene,...extraScenes]};
    if(type==="delete"){
      extraScenes=extraScenes.filter(s=>s.id!==data.scene_id);return {scene_id:scene.id};
    }
    if(type==="save"){
      sceneWrites++;
      if(failSceneSave)throw Error("Configuration changed");
      savedScene=JSON.parse(JSON.stringify(data));scene={...scene,name:data.name,slots:JSON.parse(JSON.stringify(data.slots))};sceneRevision="scene-r2";return {scene_id:scene.id};
    }
    throw Error("Unexpected scene request "+type);
  };
  const configuredScene=scene;
  scene={id:"default",name:"Default",slots:Object.fromEntries([1,2,3,4,5].map(i=>[i,fresh()]))};
  await editor.load();
  assert(editor.draft?.id==="default"&&grips().length===5&&!editor.dirty&&!sceneWrites,"Untouched default must open directly");
  const languageCatalogs=Object.fromEntries(["en","de","fr","es","it","nl","pl"].map(l=>[l,JSON.parse(fs.readFileSync(path.join(__dirname,"../custom_components/orbdeck/frontend/locales",l+".json"),"utf8"))]));
  // Language changes affect captions, not the selected scene, IDs, widget
  // values or an existing draft (including a name matching an English key).
  const originalDraft=JSON.stringify(editor.draft);
  for(const [language,catalog] of Object.entries(languageCatalogs)){
    editor._language=language;editor._messages=catalog;editor.render();
    assert(buttons(catalog["Save scene"]),"Save label missing: "+language);
    assert(field(catalog.Scene,"select").value==="default","Scene ID changed: "+language);
    assert(JSON.stringify(editor.draft)===originalDraft,"Language changed scene: "+language);
    assert(editor.content.all().some(n=>n.tag==="option"&&n.value==="disabled"&&n.textContent===catalog.Disabled),"Widget ID/label incorrect: "+language);
  }
  editor._language="en";editor._messages={};editor.render();
  await field("Scene","select").change("");
  await editor.load();
  assert(!editor.draft&&!grips().length,"Explicit empty selection must stay empty");
  scene=configuredScene;editor.sceneSelectionInitialized=false;editor.sceneSelectedId=null;
  await editor.load();
  assert(headings()==="Scene"&&field("Scene","select").value===""&&!grips().length&&buttons("Save scene").disabled&&buttons("Duplicate scene").disabled&&buttons("Delete scene").disabled&&buttons("Export scene").disabled&&!buttons("New scene").disabled&&!buttons("Import scene").disabled,"Initial configured scenes must be unselected");
  editor.shadowRoot={querySelector:()=>null};editor.updateNavigation=()=>{};editor.openDevicesView=()=>{};
  editor.switchView("devices");await editor.switchView("scenes");
  assert(!editor.draft,"Empty selection must survive tab changes");
  await field("Scene","select").change("scene-a");
  editor.selectedSlot=4;
  editor.switchView("devices");await editor.switchView("scenes");
  assert(editor.draft?.id==="scene-a"&&editor.selectedSlot===4,"Scene and orb selection must survive tab changes");
  await buttons("New scene").click();
  confirm=false;editor.switchView("devices");
  assert(editor.view==="scenes"&&editor.draft?.id===null&&editor.dirty,"Unsaved scene discard must be confirmed");
  confirm=true;editor.switchView("devices");await editor.switchView("scenes");
  assert(editor.draft?.id==="scene-a"&&editor.selectedSlot===4&&!editor.dirty,"Discarded new scene must restore saved selection");
  extraScenes=[{...configuredScene,id:"scene-b",name:"Second scene"}];
  await editor.load("scene-b");
  await buttons("Delete scene").click();
  assert(!editor.draft&&!grips().length&&field("Scene","select").value==="","Delete must clear selection even if backend returns fallback");
  await editor.load("missing",4);
  assert(!editor.draft,"Missing saved selection must not select first scene");
  // Every recipe is a portable five-slot draft and uses only explicitly mapped entities.
  assert(SCENE_TEMPLATES.map(t=>t.id).join("|")==="climate|weather|energy|printing","Template catalog is incomplete");
  for(const template of SCENE_TEMPLATES){
    assert(template.slots.length===5&&template.slots.every(s=>!s.source||template.sources.some(x=>x.id===s.source)),"Invalid recipe source role");
    const setup=newTemplateSetup(template.id);
    const missing=templateSceneDraft(template,[],setup);
    assert(missing.id===null&&Object.values(missing.slots).every(s=>!s.entity_id),"Template guessed an entity ID");
    for(const source of template.sources)setup.entities[source.id]=(source.domain||"sensor")+".test_"+source.id;
    setup.durationUnit="minutes";
    const full=templateSceneDraft(template,[{name:template.name.toUpperCase()},{name:template.name+" (2)"}],setup);
    assert(full.name===template.name+" (3)"&&full.id===null,"Template name collision was not resolved case-insensitively");
    template.slots.forEach((spec,i)=>{
      const slot=full.slots[i+1];
      assert(slot.kind===spec.settings.kind&&slot.entity_id===(spec.source?setup.entities[spec.source]:""),"Template settings or source mapping changed");
      if(slot.kind==="countdown")assert(slot.countdown_source==="duration"&&slot.countdown_unit==="minutes","Print time source unit was not applied");
    });
    const file=JSON.parse(sceneFile(full));
    assert(file.format==="orbdeck.scene"&&file.version===(template.id==="printing"?2:1)&&JSON.stringify(file.scene.slots)===JSON.stringify(full.slots)&&!Object.hasOwn(file.scene,"id"),"Template did not use standard portable scene format");
    full.slots[1].threshold_rules.push({threshold:100,color:"red"});
    assert(templateSceneDraft(template,[],setup).slots[1].threshold_rules.length===0,"Template drafts shared mutable settings");
    // Disabling missing sources affects every slot fed by that role, but not entity-free widgets.
    setup.entities={};setup.disableMissing=true;
    const partial=templateSceneDraft(template,[],setup);
    template.slots.forEach((spec,i)=>assert(spec.source?partial.slots[i+1].kind==="disabled"&&partial.slots[i+1].empty_mode==="blank":partial.slots[i+1].kind===spec.settings.kind,"Optional missing mapping not blanked"));
  }
  // Browse and map templates without touching the currently saved scene.
  const sceneSnapshot=JSON.stringify(scene),requests=[];
  const baseWs=editor.ws;
  let created;
  editor.ws=async(type,data)=>{
    requests.push(type);
    if(type==="save"){
      assert(data.scene_id===null&&data.revision===sceneRevision,"Template save must create rather than overwrite");
      created={id:"created-template",name:data.name,slots:JSON.parse(JSON.stringify(data.slots))};
      extraScenes.push(created);return {scene_id:created.id};
    }
    return baseWs(type,data);
  };
  const chooseTemplate=async title=>{
    const button=byClass("template-choice").find(n=>n.attrs["aria-label"]===title);
    assert(button,"Missing template "+title);await button.click();await Promise.resolve();
  };
  const mapPicker=(title,value)=>{
    const picker=editor.content.all().find(n=>n.tag==="ha-selector"&&n.label===title);
    assert(picker,"Missing template entity picker "+title);
    picker.events["value-changed"]({detail:{value},stopPropagation(){}});
    return picker;
  };
  await buttons("Scene templates").click();
  assert(headings()==="Scene|Scene templates"&&!buttons("Create draft")&&byClass("template-choice").length===4,"Template chooser must work with no scene selected");
  await chooseTemplate("Weather");
  const oldPicker=mapPicker("Weather entity","sensor.not_weather");
  assert(oldPicker.selector.entity.domain==="weather"&&editor.content.all().some(n=>n.textContent.includes("1 of 1 sources missing (4 orbs)")),"Wrong-domain weather source accepted or filter absent");
  await chooseTemplate("Room climate");
  oldPicker.events["value-changed"]({detail:{value:"weather.stale"},stopPropagation(){}});
  assert(!editor.templateSetup.entities.weather,"Detached picker changed a different template");
  await buttons("Close templates").click();
  assert(!editor.draft&&!requests.length&&JSON.stringify(scene)===sceneSnapshot,"Browsing templates changed the configured scene");
  // Native selector fallback still accepts an explicitly supplied entity ID.
  selectorAvailable=false;
  await buttons("Scene templates").click();await chooseTemplate("Weather");
  await new Promise(resolve=>setImmediate(resolve));
  await field("Weather entity").input("weather.manual");
  assert(editor.templateSetup.entities.weather==="weather.manual"&&editor.content.all().some(n=>n.textContent==="All template sources selected. You can adjust every widget in the draft."),"Manual template entity input did not update mapping");
  selectorAvailable=true;await buttons("Retry native picker").click();await Promise.resolve();
  assert(editor.content.all().find(n=>n.tag==="ha-selector"&&n.label==="Weather entity")?.value==="weather.manual","Retry lost manual template source");
  editor.switchView("devices");await editor.switchView("scenes");
  assert(!editor.templateSetup&&!editor.draft&&requests.join("|")==="load","Template browsing state leaked across tabs");
  requests.length=0;
  await field("Scene","select").change("scene-a");
  await field("Scene name").input("Unsaved original");
  await buttons("Scene templates").click();await chooseTemplate("Weather");
  mapPicker("Weather entity","weather.home_custom");
  confirm=false;await buttons("Create draft").click();
  assert(editor.draft.id==="scene-a"&&editor.draft.name==="Unsaved original"&&editor.dirty&&editor.templateSetup.id==="weather","Template replacement ignored discard confirmation");
  confirm=true;await buttons("Create draft").click();
  assert(editor.draft.id===null&&editor.draft.name==="Weather"&&editor.dirty&&!editor.templateSetup&&editor.draft.slots[4].entity_id==="weather.home_custom"&&editor.draft.slots[5].kind==="date"&&!requests.length,"Template not opened as unsaved editable draft");
  assert(buttons("Export scene").disabled,"Unsaved template could be exported as a saved scene");
  // A partial template is rejected by ordinary save validation, without network writes.
  await buttons("Scene templates").click();await chooseTemplate("Room climate");
  mapPicker("Room temperature","sensor.room_temperature");
  await buttons("Create draft").click();
  assert(editor.draft.slots[1].entity_id==="sensor.room_temperature"&&editor.draft.slots[4].entity_id==="sensor.room_temperature"&&!editor.draft.slots[2].entity_id,"Grouped temperature source not applied");
  await buttons("Save scene").click();
  assert(!requests.length&&notice().textContent.includes("Orb 2")&&editor.dirty,"Missing template input bypassed save validation");
  // Missing mappings may explicitly be blanked before draft creation.
  await buttons("Scene templates").click();await chooseTemplate("3D printing");
  mapPicker("Print progress","sensor.custom_progress");
  mapPicker("Remaining print time","sensor.custom_time");
  await field("Remaining time source unit","select").change("minutes");
  const disable=editor.content.all().find(n=>n.tag==="label"&&n.textContent==="Disable orbs without selected sources").children[0];
  disable.checked=true;await disable.input("");
  await buttons("Create draft").click();
  assert(editor.draft.slots[1].kind==="progress"&&editor.draft.slots[2].kind==="disabled"&&editor.draft.slots[2].empty_mode==="blank"&&editor.draft.slots[5].countdown_unit==="minutes","Template partial creation or countdown unit failed");
  assert(!requests.length&&JSON.stringify(scene)===sceneSnapshot,"Template creation wrote configuration");
  await buttons("Save scene").click();
  assert(requests.join("|")==="save|load"&&created.id===editor.draft.id&&!editor.dirty&&!buttons("Export scene").disabled&&JSON.stringify(scene)===sceneSnapshot,"Template save did not create an independent ordinary scene");
  const portable=JSON.parse(sceneFile(created));
  assert(portable.version===2&&portable.scene.slots[5].entity_id==="sensor.custom_time","Saved template export lost mapped countdown");
  extraScenes=[];editor.ws=baseWs;await editor.load(null);
  delete editor.openDevicesView;
  await field("Scene","select").change("scene-a");
  assert(grips().length===5&&buttons("Save scene").disabled,"Scene drag handles or clean draft incorrect");
  const savedBefore=JSON.stringify(scene),beforeRaster=editor.canvases[0].ctx.calls.slice();
  gesture(0,byClass("orb-slot")[0]);
  gesture(0,null);
  for(const cancel of ["pointercancel","lostpointercapture","escape","blur"])gesture(0,byClass("orb-slot")[4],{cancel});
  assert(!editor.dirty&&JSON.stringify(scene)===savedBefore&&!sceneWrites,"Cancelled or same-slot drag changed scene");
  const tap=grips()[0];hit=byClass("orb-slot")[4];tap.pointer("pointerdown");tap.pointer("pointerup");assert(!editor.dirty,"Tap became drag");
  const right=grips()[0];right.pointer("pointerdown",{button:2});right.pointer("pointermove",{clientX:30});right.pointer("pointerup");assert(!editor.dirty,"Right mouse button reorder");
  editor.unitModes.set(1,"custom");editor.numericOnly.set(5,false);
  editor.setSaveFeedback({text:"Orb 1: test error",error:true,slot:1});
  gesture(0,byClass("orb-slot")[4],{pointerType:"touch"});
  assert(editor.dirty&&!buttons("Save scene").disabled&&editor.selectedSlot===5&&!editor.saveFeedback,"Scene drag did not update draft, selection and feedback");
  assert(editor.draft.slots[5].empty_text==="ORB 1"&&editor.draft.slots[1].empty_text==="ORB 5"&&editor.draft.slots[5].threshold_rules[0].threshold===1,"Scene drag did not swap complete configs");
  assert(editor.unitModes.get(5)==="custom"&&editor.numericOnly.get(1)===false&&!editor.unitModes.has(1),"Transient preferences did not follow widgets");
  assert(JSON.stringify(editor.canvases[4].ctx.calls)===JSON.stringify(beforeRaster),"Moved preview no longer matches source widget pixels");
  assert(JSON.stringify(scene)===savedBefore&&!sceneWrites,"Scene drag persisted without save");
  await buttons("←").click();
  assert(editor.selectedSlot===4&&focused===buttons("←")&&editor.draft.slots[4].empty_text==="ORB 1","Keyboard move or focus recovery failed");
  const abandoned=grips()[3];hit=byClass("orb-slot")[0];abandoned.pointer("pointerdown");abandoned.pointer("pointermove",{clientX:30});
  editor.setSceneBusy(true);abandoned.pointer("pointerup",{clientX:30});editor.setSceneBusy(false);
  assert(editor.selectedSlot===4&&editor.draft.slots[4].empty_text==="ORB 1"&&abandoned.captured==null,"Busy scene accepted in-flight drag");
  failSceneSave=true;await buttons("Save scene").click();
  assert(notice().textContent==="Configuration changed"&&editor.dirty&&JSON.stringify(scene)===savedBefore,"Revision failure lost or saved draft");
  const afterFailure=grips()[3];hit=byClass("orb-slot")[0];afterFailure.pointer("pointerdown");afterFailure.pointer("pointermove",{clientX:30});
  editor.setSceneBusy(true);afterFailure.pointer("pointerup",{clientX:30});editor.setSceneBusy(false);
  assert(afterFailure.captured==null&&editor.selectedSlot===4&&editor.draft.slots[4].empty_text==="ORB 1","Failed save detached active reorder lifecycle");
  failSceneSave=false;await buttons("Save scene").click();
  assert(savedScene.revision==="scene-r1"&&savedScene.slots[4].empty_text==="ORB 1"&&editor.selectedSlot===4&&!editor.dirty,"Save/reload did not persist reordered scene and selection");
  // The spanning draft is excluded even if a stale grip receives a pointerup.
  const stale=grips()[0];hit=byClass("orb-slot")[3];stale.pointer("pointerdown");stale.pointer("pointermove",{clientX:30});
  const span={...fresh(),kind:"span_text",label:"HELLO"};
  editor.open({id:null,name:"Spanning",slots:Object.fromEntries([1,2,3,4,5].map(i=>[i,{...span}]))});
  editor.render();stale.pointer("pointerup",{clientX:30});
  assert(!grips().length&&!buttons("←")&&!buttons("→")&&!editor.dirty&&!editor.swapOrbs(1,2),"Spanning scene exposed reorder or accepted stale drop");
  // Widget names sort alphabetically within their existing categories.
  const groups=field("Widget type","select").children;
  assert(groups[0].value==="disabled","Disabled must stay first");
  assert(groups.slice(1).map(group=>group.children.map(n=>n.textContent).join("|")).join(";")===
    "Large value|Sensor|Status|Text;Gauge|Graph|Progress;Analog Clock|Calendar|Countdown|Date|Weather;Multi-Orb Graph|Multi-Orb Progress|Multi-Orb Text|Multi-Orb Value",
    "Widget choices are not alphabetical within groups");
  // Native HA date and time selectors edit the target, preserving local/offset semantics.
  editor.open(scene,1);editor.render();
  await field("Widget type","select").change("countdown");
  await Promise.resolve();
  assert(editor.draft.slots[1].countdown_source==="timer"&&editor.entitySelector.selector.entity.domain==="timer","Countdown did not default to timer source");
  await field("Countdown source","select").change("target");
  await Promise.resolve();
  const targetPicker=type=>editor.content.all().find(n=>n.tag==="ha-selector"&&Object.hasOwn(n.selector,type));
  const selectValue=(type,value)=>{const p=targetPicker(type);assert(p,"Missing "+type+" picker");p.events["value-changed"]({detail:{value},stopPropagation(){}});};
  assert(editor.draft.slots[1].entity_id===""&&!targetPicker("entity")&&targetPicker("date")&&targetPicker("time"),"Fixed target did not use native date/time selectors");
  for(const [type,title] of [["date","Date"],["time","Time"]]){
    const picker=targetPicker(type);
    assert(picker.parent.className==="countdown-date-field"&&picker.parent.children[0].textContent===title&&picker.attrs["aria-label"]===title&&!picker.label,"Date/time controls must use matching external labels");
  }
  assert(targetPicker("date").parent.parent===targetPicker("time").parent.parent,"Date/time controls must share a responsive row");
  assert(targetPicker("date").value===undefined&&targetPicker("time").value==="00:00:00","New target must not fabricate a date");
  selectValue("date","2027-01-01");selectValue("time","08:15:30");
  assert(editor.draft.slots[1].countdown_target==="2027-01-01T08:15:30","Picker did not produce local ISO target");
  assert(editor.dirty&&!buttons("Save scene").disabled,"Picker did not mark draft changed");
  selectValue("date",undefined);
  const countBefore=sceneWrites;await buttons("Save scene").click();
  assert(sceneWrites===countBefore&&notice().textContent.includes("valid, unambiguous"),"Cleared countdown target reached server");
  editor.render();await Promise.resolve();
  assert(targetPicker("date").value===undefined&&targetPicker("time").value==="08:15:30","Incomplete picker draft lost its time");
  selectValue("date","2027-01-01");
  await buttons("Save scene").click();await Promise.resolve();
  assert(savedScene.slots[1].countdown_target==="2027-01-01T08:15:30"&&!editor.dirty,"Fixed target did not save");
  assert(targetPicker("date").value==="2027-01-01"&&targetPicker("time").value==="08:15:30","Saved target did not reload into selectors");
  // The manual mode remains available for explicit offsets and DST ambiguity.
  await buttons("Enter ISO date/time manually").click();
  await field("ISO date/time").input("2027-02-30T00:00:00");
  const invalidBefore=sceneWrites;await buttons("Save scene").click();
  assert(sceneWrites===invalidBefore&&notice().textContent.includes("valid, unambiguous"),"Invalid countdown target reached server");
  await field("ISO date/time").input("2027-01-01T00:00:00.123456+01:00");
  await buttons("Save scene").click();await Promise.resolve();
  assert(savedScene.slots[1].countdown_target==="2027-01-01T00:00:00.123456+01:00"&&!editor.dirty,"Explicit target did not save");
  assert(targetPicker("date").value==="2027-01-01"&&targetPicker("time").value==="00:00:00","Explicit target wall time changed");
  selectValue("time","00:00:00");
  assert(!editor.dirty&&editor.draft.slots[1].countdown_target.endsWith(".123456+01:00"),"Picker initialization discarded fractional seconds or offset");
  selectValue("date","2027-01-02");
  assert(editor.draft.slots[1].countdown_target==="2027-01-02T00:00:00.123456+01:00","Date edit discarded fractional seconds or offset");
  selectValue("time","02:00:00");
  assert(editor.draft.slots[1].countdown_target==="2027-01-02T02:00:00+01:00","Time edit discarded the explicit offset");
  // Unavailable native components leave the ISO entry usable.
  selectorAvailable=false;editor.render();
  await new Promise(resolve=>setImmediate(resolve));
  assert(field("ISO date/time").value==="2027-01-02T02:00:00+01:00"&&buttons("Retry native picker"),"Missing native selector left target inaccessible");
  selectorAvailable=true;await buttons("Retry native picker").click();await Promise.resolve();
  assert(targetPicker("date").value==="2027-01-02"&&targetPicker("time").value==="02:00:00","Retry changed countdown target");
  await field("Widget type","select").change("disabled");
  assert(!("countdown_source" in editor.draft.slots[1]),"Countdown fields leaked into non-countdown widget");
  await field("Widget type","select").change("text");
  await field("Static text").input("DRUCK FERTIG");
  assert(field("Text alignment","select").value==="center"&&field("Text size","select").value==="auto"&&field("Line limit","select").value==="4","Legacy single text defaults changed");
  const autoRaster=JSON.stringify(editor.canvases[0].ctx.calls);
  await field("Text alignment","select").change("left");
  await field("Text size","select").change("small");
  await field("Line limit","select").change("2");
  assert(editor.draft.slots[1].text_alignment==="left"&&editor.draft.slots[1].text_size==="small"&&editor.draft.slots[1].text_max_lines==="2"&&JSON.stringify(editor.canvases[0].ctx.calls)!==autoRaster,"Text controls failed to change draft or preview");
  await buttons("Save scene").click();
  assert(savedScene.slots[1].text_alignment==="left"&&savedScene.slots[1].text_size==="small"&&!editor.dirty&&field("Line limit","select").value==="2","Formatted single text not retained after save/reload");
  await field("Widget type","select").change("span_text");
  assert(!Object.hasOwn(editor.draft.slots[1],"text_size")&&!Object.hasOwn(editor.draft.slots[1],"text_max_lines"),"Single text options leaked into span text");
  await field("Static text").input("OK");
  await field("Scroll mode","select").change("always");
  await field("Scroll speed","select").change("fast");
  await field("Text alignment","select").change("right");
  assert(Object.values(editor.draft.slots).every(slot=>slot.marquee_mode==="always"&&slot.marquee_speed==="fast"&&slot.text_alignment==="right"),"Multi text options not shared across orbs");
  await field("Scroll mode","select").change("off");
  assert(!editor.content.all().some(n=>n.tag==="label"&&n._text==="Scroll speed"),"Static mode displayed an inactive scroll speed");
  await field("Widget type","select").change("sensor");
  assert(Object.values(editor.draft.slots).every(slot=>!Object.hasOwn(slot,"marquee_mode")&&!Object.hasOwn(slot,"marquee_speed")&&!Object.hasOwn(slot,"text_alignment")),"Text options leaked into unrelated widgets");
  // MDI uses the native icon selector with a manual name fallback.
  const beforeMdiWs=editor.ws;
  editor.ws=async(type,data)=>{
    if(type==="mdi")return {samples:data.name==="mdi:thermometer"||data.name==="mdi:air-filter"?Array(72).fill(0x55):null};
    return beforeMdiWs(type,data);
  };
  editor._hass.states["sensor.mdi"]={state:"24",attributes:{unit_of_measurement:"°C",friendly_name:"MDI"}};
  const sourcePicker=editor.content.all().find(n=>n.tag==="ha-selector"&&n.selector?.entity);
  sourcePicker.events["value-changed"]({detail:{value:"sensor.mdi"},stopPropagation(){}});
  await Promise.resolve();
  await field("Symbol","select").change("mdi");await Promise.resolve();
  const iconPicker=()=>editor.content.all().find(n=>n.tag==="ha-selector"&&n.selector?.icon);
  assert(iconPicker(),"Native MDI picker missing");
  iconPicker().events["value-changed"]({detail:{value:"mdi:thermometer"},stopPropagation(){}});
  await new Promise(resolve=>setImmediate(resolve));
  assert(editor.draft.slots[1].icon==="mdi:thermometer"&&editor.mdiPreview.mask(editor.draft.slots[1]).length===72,"MDI mask not loaded");
  await buttons("Save scene").click();await Promise.resolve();
  assert(savedScene.slots[1].icon==="mdi:thermometer"&&!editor.dirty&&field("Symbol","select").value==="mdi","MDI name did not persist");
  iconPicker().events["value-changed"]({detail:{value:"mdi:thermometer"},stopPropagation(){}});
  assert(!editor.dirty,"Picker initialization changed a saved MDI scene");
  await buttons("Enter MDI name").click();await field("MDI icon name").input("air-filter");
  await new Promise(resolve=>setImmediate(resolve));
  assert(editor.draft.slots[1].icon==="mdi:air-filter","Manual MDI name did not normalize");
  await buttons("Use icon picker").click();await Promise.resolve();
  assert(iconPicker().value==="mdi:air-filter","Native picker lost the manual selection");
  iconPicker().events["value-changed"]({detail:{value:"mdi:unknown-orbdeck-icon"},stopPropagation(){}});
  await new Promise(resolve=>setImmediate(resolve));
  const mdiWrites=sceneWrites;await buttons("Save scene").click();
  assert(sceneWrites===mdiWrites&&notice().textContent.includes("included MDI"),"Unsupported icon reached backend save");
  await field("Symbol","select").change("power");
  assert(editor.draft.slots[1].icon==="power"&&!iconPicker(),"Legacy symbol selection broken");
  editor.content.replaceChildren();editor.view="sources";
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
    if(type==="sources/delete"){
      snapshot={revision:"r3",sources:snapshot.sources.filter(source=>source.id!==data.source_id)};return snapshot;
    }
    throw Error("Unexpected request "+type);
  };
  await editor.openSourcesView();
  assert(headings()==="Data source"&&field("Data source","select").value==="","Initial data source must be unselected");
  assert(buttons("Save source").disabled&&buttons("Test API").disabled&&buttons("Duplicate source").disabled&&buttons("Delete source").disabled,"Unselected source exposes editing actions");
  await field("Data source","select").change("source-id");
  assert(headings()==="Data source|Connection settings|Sensor fields","Source cards differ");
  editor.content.replaceChildren();await editor.openSourcesView();
  assert(field("Data source","select").value==="source-id","Source selection not retained after returning");
  await buttons("New source").click();
  assert(field("Data source","select").value===""&&field("Source name").value==="","New source draft not blank");
  confirm=false;
  assert(!editor.sourcesLeave(),"Dirty new source did not guard view switch");
  confirm=true;
  assert(editor.sourcesLeave(),"Discard confirmation failed");
  editor.content.replaceChildren();await editor.openSourcesView();
  assert(field("Data source","select").value==="source-id","Discarded new source lost saved selection");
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
  assert(field("Data source","select").value==="new-id","New saved source not selected");
  editor.content.replaceChildren();await editor.openSourcesView();
  assert(field("Data source","select").value==="new-id","New saved source not retained across tabs");
  await buttons("Delete source").click();
  assert(headings()==="Data source"&&field("Data source","select").value===""&&buttons("Test API").disabled,"Delete selected another source instead of clearing");
  await field("Data source","select").change("source-id");
  const savedSources=snapshot;
  snapshot={...snapshot,sources:[]};
  editor.content.replaceChildren();await editor.openSourcesView();
  assert(headings()==="Data source"&&field("Data source","select").value===""&&!buttons("New source").disabled,"Missing or empty source library not handled");
  snapshot=savedSources;
  await buttons("Reload / discard").click();
  assert(field("Data source","select").value==="","Reload resurrected deleted selection");
  const dup=duplicateApiSource({...existing,headers:{Authorization:"SECRET"},fields:existing.fields},["API copy","api copy 2"]);
  assert(dup.name==="API copy 3"&&!JSON.stringify(dup).includes("SECRET")&&!dup.fields[0].id,"Unsafe duplicate");
  editor.content.replaceChildren();
  let rotationSaved=null;
  let rotationSnapshot={revision:"r1",devices:[{id:"device",title:"OrbDeck",rotation_id:"rotation"},{id:"second",title:"Second OrbDeck",rotation_id:null}],rotations:[{id:"rotation",name:"Office",steps:[{scene_id:"__clock__",duration:5},{scene_id:"scene",duration:10},{scene_id:"__clock__",duration:15}]}],scenes:[{id:"scene",name:"Office"}],clock_step:"__clock__",min_duration:5,max_duration:3600,max_steps:40};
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
  editor.view="rotation";
  await editor.openRotationView();
  assert(headings()==="Rotation"&&field("Rotation","select").value===""&&!grips().length,"Initial rotation must be unselected");
  await field("Rotation","select").change("rotation");
  assert(headings()==="Rotation|Scene playlist","Rotation cards differ");
  editor.content.replaceChildren();await editor.openRotationView();
  assert(field("Rotation","select").value==="rotation"&&headings()==="Rotation|Scene playlist","Selection not retained after returning");
  await buttons("New rotation").click();
  assert(field("Rotation","select").value===""&&field("Rotation name").value==="","New draft not blank");
  confirm=false;
  assert(!editor.rotationLeave(),"Dirty new rotation did not guard view switch");
  confirm=true;
  assert(editor.rotationLeave(),"Discard confirmation failed");
  editor.content.replaceChildren();await editor.openRotationView();
  assert(field("Rotation","select").value==="rotation","Discarded new draft lost saved selection");
  assert(buttons("Save rotation").disabled,"Clean rotation can be saved");
  assert(buttons("Delete rotation").disabled,"Assigned rotation deletable");
  assert(grips().length===3,"Rotation grips missing");
  let frame=null;
  doc.defaultView.requestAnimationFrame=fn=>{frame=fn;return 1;};
  doc.defaultView.cancelAnimationFrame=()=>{frame=null;};
  doc.defaultView.innerHeight=500;
  editor.scrollTop=0;editor.getBoundingClientRect=()=>({top:0,bottom:500,left:0,right:500});
  const edgeGrip=grips()[0];hit=byClass("rotation-row")[2];
  edgeGrip.pointer("pointerdown",{clientY:100});edgeGrip.pointer("pointermove",{clientX:20,clientY:480});
  assert(frame,"Drag at bottom edge did not schedule scrolling");
  const tick=frame;frame=null;tick();
  assert(editor.scrollTop>0&&frame,"Holding at edge did not scroll");
  edgeGrip.pointer("pointercancel");
  assert(frame===null&&edgeGrip.captured==null&&buttons("Save rotation").disabled,"Cancelled edge scroll changed draft or leaked frame");
  delete doc.defaultView.requestAnimationFrame;delete doc.defaultView.cancelAnimationFrame;
  const durations=()=>editor.content.all().filter(n=>n.tag==="label"&&n._text==="Seconds").map(n=>Number(n.children.find(c=>c.tag==="input").value));
  gesture(0,null,{pointerType:"touch"});gesture(0,byClass("rotation-row")[0]);gesture(0,byClass("rotation-row")[2],{cancel:"escape"});
  assert(buttons("Save rotation").disabled&&durations().join(",")==="5,10,15","Cancelled rotation reorder changed draft");
  gesture(0,byClass("rotation-row")[2],{pointerType:"touch"});
  assert(durations().join(",")==="10,15,5"&&!buttons("Save rotation").disabled&&!rotationSaved,"Rotation drag did not move complete step to target index");
  assert(rotationSnapshot.rotations[0].steps.map(s=>s.duration).join(",")==="5,10,15","Rotation drag persisted without save");
  gesture(2,byClass("rotation-row")[0]);
  assert(durations().join(",")==="5,10,15","Reverse movement failed");
  const arrow=editor.content.all().find(n=>n.attrs["aria-label"]==="Move step 1 down");
  await arrow.click();assert(durations().join(",")==="10,5,15"&&focused.attrs["aria-label"]==="Move step 2 down","Step keyboard alternative/focus failed");
  await editor.content.all().find(n=>n.attrs["aria-label"]==="Move step 2 up").click();
  gesture(0,byClass("rotation-row")[2]);
  await field("Seconds").input("1");
  await buttons("Save rotation").click();
  assert(notice().className.includes("error")&&rotationSaved===null,"Invalid duration accepted");
  await field("Seconds").input("20");
  await editor.content.all().find(n=>n.attrs["aria-label"]==="Add condition to step 1").click();
  await buttons("Save rotation").click();
  assert(notice().textContent.startsWith("Step 1:")&&rotationSaved===null,"Incomplete condition was saved");
  let picker=editor.content.all().find(n=>n.tag==="ha-selector");
  assert(picker&&picker.label==="Condition entity","Native entity selector missing");
  editor._hass.states["input_number.power"]={state:"42"};
  picker.events["value-changed"]({detail:{value:"input_number.power"},stopPropagation(){}});
  assert(byClass("condition-state")[0].textContent==="Current state: 42","Condition state hint not updated");
  await field("State").input("on");
  await buttons("Numeric state").click();
  assert(field("Above").value===""||field("Above").value===null,"Switching to numeric reused state value");
  await buttons("Save rotation").click();
  assert(notice().textContent.startsWith("Step 1:")&&rotationSaved===null,"Missing numeric threshold accepted");
  await field("Above").input("25");
  const inclusive=()=>byClass("check-row").find(n=>n.textContent.includes("Include equality")).children[0];
  inclusive().checked=true;await inclusive().events.input();
  // Set a dynamic upper limit and scalar source attribute.
  editor._hass.states["input_number.power"].attributes={level:42};
  picker=editor.content.all().find(n=>n.tag==="ha-selector");
  // Attributes are populated from the entity as the condition is rendered.
  const upperEntity=byClass("condition-limit")[1].all().find(n=>n.tag==="input"&&n.type==="radio"&&n.value==="entity");
  upperEntity.checked=true;await upperEntity.events.change();
  await field("Attribute (optional)","select").change("level");
  const limitPicker=editor.content.all().find(n=>n.tag==="ha-selector"&&n.label==="Upper limit entity");
  assert(limitPicker,"Dynamic bound picker missing");
  limitPicker.events["value-changed"]({detail:{value:"sensor.limit"},stopPropagation(){}});
  assert(byClass("condition-state")[0].textContent==="Current attribute: 42","Attribute hint not updated");
  gesture(0,byClass("rotation-row")[2]);
  assert(byClass("rotation-condition")[0].parent===byClass("rotation-row")[2]&&Number(field("Above").value)===25,"Condition did not travel with step");
  gesture(2,byClass("rotation-row")[0]);
  assert(Number(field("Above").value)===25&&byClass("rotation-condition")[0].parent===byClass("rotation-row")[0],"Condition lost after reverse reorder");
  await buttons("Save rotation").click();
  assert(rotationSaved.steps.map(s=>s.duration).join(",")==="20,15,5"&&rotationSaved.steps[0].scene_id==="scene"&&rotationSaved.rotation_id==="rotation"&&rotationSaved.revision==="r1","Reordered rotation save payload changed");
  const expectedCondition={entity_id:"input_number.power",operator:"range",above:{value:25,inclusive:true},below:{entity_id:"sensor.limit",inclusive:false},attribute:"level"};
  assert(JSON.stringify(rotationSaved.steps[0].condition)===JSON.stringify(expectedCondition),"Conditional step not saved");
  assert(byClass("condition-summary")[0].attrs["aria-expanded"]==="false","Saved condition not collapsed");
  await byClass("condition-summary")[0].click();
  assert(Number(field("Above").value)===25&&buttons("Save rotation").disabled,"Condition reload changed draft");
  assert(durations().join(",")==="20,15,5","Reordered rotation not restored after save");
  assert(notice().textContent.startsWith("Rotation saved")&&buttons("Save rotation").disabled,"Rotation save feedback missing");
  await buttons("Duplicate rotation").click();
  await byClass("condition-summary")[0].click();
  assert(field("Rotation name").value==="Office copy"&&Number(field("Above").value)===25,"Conditional duplicate incorrect");
  await buttons("Remove condition").click();
  assert(!byClass("rotation-condition").length,"Remove condition left controls");
  // Exercise native picker unavailable fallback with a new condition.
  selectorAvailable=false;
  await editor.content.all().find(n=>n.attrs["aria-label"]==="Add condition to step 2").click();
  for(let i=0;i<6;i++)await Promise.resolve();
  await field("Condition entity ID").input("binary_sensor.printing");
  await field("State").input("on");
  assert(byClass("condition-state")[0].textContent==="Current state: Not available","Missing condition source hint incorrect");
  selectorAvailable=true;
  await buttons("Save rotation").click();
  assert(rotationSaved.rotation_id===null&&rotationSaved.name==="Office copy"&&rotationSaved.steps[1].condition.entity_id==="binary_sensor.printing"&&!rotationSaved.steps[0].condition,"Copy condition edit failed");
  assert(rotationSnapshot.rotations.find(r=>r.id==="rotation").steps[0].condition.above.value===25,"Copy changed original condition");
  assert(!buttons("Delete rotation").disabled,"Unassigned copy not deletable");
  await buttons("Delete rotation").click();
  assert(rotationSnapshot.rotations.length===1&&rotationSnapshot.rotations[0].id==="rotation","Wrong rotation deleted");
  assert(field("Rotation","select").value===""&&!grips().length,"Delete did not clear selection");
  const savedRange=rotationSnapshot.rotations[0].steps[0].condition;
  rotationSnapshot.rotations[0].steps[0].condition={entity_id:"sensor.power",operator:"lte",value:55};
  await field("Rotation","select").change("rotation");
  await byClass("condition-summary")[0].click();
  assert(Number(field("Below").value)===55&&inclusive().checked&&buttons("Save rotation").disabled,"Legacy inclusive threshold not rendered losslessly");
  await buttons("Done").click();
  assert(buttons("Save rotation").disabled,"Condition expand/collapse marked dirty");
  rotationSnapshot.rotations[0].steps[0].condition=savedRange;
  editor.cancelReorder();editor.content.replaceChildren();editor.dirty=false;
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
  editor.content.replaceChildren();
  let actionPayload=null;
  const firstDevice={id:"one",title:"First Orb",status:"online",presentation:"Widgets",presentation_layer:"Override",scene_id:"office",companion_device_id:"comp-one",native_device_id:"hw-one",rotation_id:"loop",rotation_enabled:true,rotation_active:true,rotation_pending:false,rotation_waiting:true,rotation_step:null,step_number:null,total_steps:2,can_display:true,can_assign:true,loaded:true};
  const secondDevice={id:"two",title:"Second Orb",status:"offline",presentation:null,scene_id:"default",companion_device_id:"comp-two",native_device_id:"hw-two",rotation_id:null,rotation_enabled:true,rotation_active:false,rotation_pending:true,step_number:null,total_steps:0,can_display:false,can_assign:true,loaded:true};
  let deviceSnapshot={revision:"rot-r1",scenes:[{id:"office",name:"Office"},{id:"default",name:"Default"}],rotations:[{id:"loop",name:"Loop",steps:2}],devices:[firstDevice,secondDevice]},loadFails=false, delayedLoad=null;
  editor.ws=async(type,data)=>{
    if(type==="devices/load"){if(loadFails)throw Error("Offline backend");if(delayedLoad){const pending=delayedLoad;delayedLoad=null;return pending;}return deviceSnapshot;}
    if(type==="devices/action"){
      actionPayload=data;
      deviceSnapshot={...deviceSnapshot,devices:deviceSnapshot.devices.map(d=>d.id===data.entry_id?{...d,scene_id:data.scene_id??d.scene_id,rotation_id:data.action==="assign_rotation"?data.rotation_id:d.rotation_id}:d)};
      return deviceSnapshot;
    }
    throw Error("Unexpected request "+type);
  };
  await editor.openDevicesView();
  try{
    const card=name=>editor.content.all().find(n=>n.tag==="section"&&n.textContent.startsWith(name));
    const control=(name,label)=>card(name).all().find(n=>n.tag==="button"&&n.textContent===label);
    const select=(name,label)=>card(name).all().find(n=>n.tag==="label"&&n._text===label).children.find(n=>n.tag==="select");
    assert(card("First Orb").textContent.includes("Widgets · Override"),"Actual presentation missing");
    assert(card("Second Orb").textContent.includes("Pending restore"),"Pending status missing");
    assert(card("First Orb").textContent.includes("Waiting for conditions")&&control("First Orb","Start rotation").disabled&&!control("First Orb","Stop rotation").disabled,"Conditional waiting not shown or stoppable");
    assert(control("Second Orb","Activate scene").disabled&&control("Second Orb","Start rotation").disabled,"Offline display actionable");
    assert(!control("Second Orb","Stop rotation").disabled,"Pending stop must remain available");
    await select("First Orb","Widget scene").change("default");
    await control("First Orb","Activate scene").click();
    assert(actionPayload.entry_id==="one"&&actionPayload.scene_id==="default"&&actionPayload.action==="activate_scene","Wrong scene target");
    await select("Second Orb","Rotation").change("loop");
    await control("Second Orb","Assign rotation").click();
    assert(actionPayload.entry_id==="two"&&actionPayload.rotation_id==="loop"&&actionPayload.revision==="rot-r1","Wrong offline assignment target");
    assert(card("First Orb").all().some(n=>n.tag==="a"&&n.href==="/config/devices/device/hw-one"),"Native settings link missing");
    loadFails=true;await buttons("Refresh").click();
    assert(control("First Orb","Activate scene").disabled,"Stale snapshot actions still enabled");
    loadFails=false;await buttons("Refresh").click();
    assert(!control("First Orb","Activate scene").disabled,"Refresh did not recover actions");
    let finishPoll;
    const oldSnapshot=deviceSnapshot;
    delayedLoad=new Promise(resolve=>{finishPoll=resolve;});
    const oldRefresh=buttons("Refresh").click();
    await select("First Orb","Widget scene").change("office");
    await control("First Orb","Activate scene").click();
    finishPoll(oldSnapshot);await oldRefresh;
    assert(card("First Orb").textContent.includes("Selected widget sceneOffice"),"Stale refresh overwrote action response");
  }finally{clearInterval(editor.devicesTimer);}
  return "Scene drag/preview/save, source/rotation drag/save, backup and devices view smoke checks passed";
}
checkEditorViews(fs.readFileSync(path.join(__dirname,"../custom_components/orbdeck/frontend/editor.js"),"utf8")).then(console.log).catch(err=>{console.error(err);process.exitCode=1;});
