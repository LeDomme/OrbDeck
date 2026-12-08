// Local OrbDeck editor. No external libraries or network requests outside HA.
const COLORS = {teal:"#35d6ca",green:"#67e878",amber:"#ffb030",red:"#ff5252",blue:"#62acff",white:"#eeeeee"};
const KINDS = ["disabled","sensor","gauge","progress","status","graph"];
const PERIODS = [15,30,60,180,360,720,1440];
const fresh = () => ({kind:"disabled",entity_id:"",label:"",unit:"",color:"teal",decimals:1,minimum:0,maximum:100,graph_auto_scale:true,graph_minutes:60,threshold_rules:[],status_rules:[]});
const clone = x => JSON.parse(JSON.stringify(x));
const el = (tag, text, cls) => {const e=document.createElement(tag); if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
const pixel = (v, n) => [...String(v??"").normalize("NFC").trim()].map(c=>c==="µ"||c==="μ"?"µ":c==="ß"?c:c.toUpperCase()).join("").replace(/[^A-Z0-9 .,%/\+\-!?:°ÄÖÜßµ²³₂]/gu,"?").slice(0,n).trim();
const finite = v => v!=="" && v!=null && Number.isFinite(Number(v));
function valueText(value, decimals) {
  if(!finite(value))return pixel(value,8)||"--";
  const n=Number(value);
  for(let p=decimals;p>=0;p--){const v=n.toFixed(p);if(v.length<=8)return v;}
  for(let p=2;p>=0;p--){const v=n.toExponential(p).toUpperCase().replace(/E([+-])(\d)$/,"E$10$2");if(v.length<=8)return v;}
  return "--";
}
function display(slot, state) {
  if(slot.kind==="disabled")return {empty:true};
  const raw=state?.state, number=finite(raw)?Number(raw):null;
  const label=pixel(slot.label||state?.attributes?.friendly_name||slot.entity_id,10)||"SENSOR";
  let color=slot.color;
  if(raw==null||raw==="unknown"||raw==="unavailable"||(["gauge","progress","graph"].includes(slot.kind)&&number===null))
    return {empty:false,stale:true,label,color:COLORS[color]};
  let val=valueText(raw,slot.decimals);
  if(slot.kind==="status") {
    const rule=slot.status_rules.find(r=>String(r.state).toLowerCase()===String(raw).toLowerCase());
    if(rule){color=rule.color;val=pixel(rule.text||raw,8);}
  } else if(number!==null) {
    for(const rule of [...slot.threshold_rules].sort((a,b)=>a.threshold-b.threshold))if(number>=Number(rule.threshold))color=rule.color;
  }
  const span=Number(slot.maximum)-Number(slot.minimum);
  return {label,value:val,unit:pixel(slot.unit||state?.attributes?.unit_of_measurement||"",7),color:COLORS[color]||COLORS.teal,
    percent:span>0&&number!==null?Math.max(0,Math.min(100,Math.round((number-Number(slot.minimum))*100/span))):0,number};
}
function draw(canvas, slot, state, samples) {
  const x=canvas.getContext("2d");x.clearRect(0,0,240,240);
  x.fillStyle="#000";x.beginPath();x.arc(120,120,119,0,Math.PI*2);x.fill();
  x.strokeStyle="#18232a";x.lineWidth=1;x.beginPath();x.arc(120,120,112,0,Math.PI*2);x.stroke();
  const v=display(slot,state);
  function text(s,y,size,color,max=170){x.fillStyle=color;x.textAlign="center";x.textBaseline="middle";x.font="bold "+size+"px monospace";while(x.measureText(s).width>max&&size>8)x.font="bold "+(--size)+"px monospace";x.fillText(s,120,y);}
  if(v.empty){text("NO DATA",120,22,"#82919b");return;}
  if(v.stale){text(v.label,65,21,v.color);text("--",120,40,"#82919b");text("STALE",164,19,"#82919b");return;}
  if(slot.kind==="gauge") {
    for(let i=0;i<40;i++){const a=(135+i*270/39)*Math.PI/180;x.fillStyle=i<Math.round(v.percent*40/100)?v.color:"#1e282f";x.beginPath();x.arc(120+99*Math.cos(a),120+99*Math.sin(a),4,0,Math.PI*2);x.fill();}
  }
  const graph=slot.kind==="graph",gauge=slot.kind==="gauge";
  text(v.label,graph?47:gauge?76:65,20,v.color,gauge?130:170);
  text(v.value,graph?95:118,40,slot.kind==="status"?v.color:"#f0f0f0",gauge?138:176);
  text(v.unit,graph?132:158,18,"#82919b",140);
  if(slot.kind==="status"){x.fillStyle=v.color;x.beginPath();x.arc(120,196,8,0,Math.PI*2);x.fill();}
  if(slot.kind==="progress"){x.fillStyle="#1e282f";x.fillRect(55,190,130,12);x.fillStyle=v.color;x.fillRect(55,190,130*v.percent/100,12);}
  if(graph){x.strokeStyle="#1e282f";x.beginPath();x.moveTo(55,154);x.lineTo(55,192);x.lineTo(185,192);x.stroke();
    if(samples.length>1){let lo=slot.graph_auto_scale?Math.min(...samples):Number(slot.minimum),hi=slot.graph_auto_scale?Math.max(...samples):Number(slot.maximum);x.strokeStyle=v.color;x.lineWidth=2;x.beginPath();samples.forEach((s,i)=>{const p=hi>lo?Math.max(0,Math.min(1,(s-lo)/(hi-lo))):.5;const px=55+130*i/(samples.length-1),py=191-37*p;i?x.lineTo(px,py):x.moveTo(px,py);});x.stroke();}
    else text("LIVE",173,12,"#82919b",110);
  }
}
class OrbDeckEditor extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});this.entries=[];this.scenes=[];this.draft=null;this.selectedSlot=1;this.dirty=false;this.busy=false;this.samples=new Map();}
  set hass(value){this._hass=value;if(!this.started&&this.isConnected){this.started=true;this.build();this.loadEntries();}this.redraw();}
  get hass(){return this._hass;}
  connectedCallback(){if(this._hass&&!this.started){this.started=true;this.build();this.loadEntries();}}
  disconnectedCallback(){this.started=false;}
  set narrow(value){this._narrow=value;}
  ws(type,data={}){return this._hass.callWS({type:"orbdeck/editor/"+type,...data});}
  build(){
    this.shadowRoot.replaceChildren();
    const style=el("style");style.textContent=`
      :host{display:block;color:var(--primary-text-color);font-family:var(--paper-font-body1_-_font-family,Roboto,sans-serif);height:100%;overflow:auto}
      header{position:sticky;top:0;background:var(--app-header-background-color,var(--primary-color));color:var(--app-header-text-color,#fff);padding:16px;display:flex;align-items:center;gap:14px;z-index:2}
      header h1{font-size:20px;margin:0;font-weight:500} main{max-width:1120px;margin:auto;padding:20px;box-sizing:border-box}
      .bar{display:flex;flex-wrap:wrap;gap:12px;align-items:end;margin-bottom:16px}.bar label{flex:1;min-width:145px}
      .panel{border:1px solid var(--divider-color,#444);border-radius:14px;padding:18px;background:var(--card-background-color);margin-bottom:16px}
      .orbs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
      .orb{background:transparent!important;border:2px solid transparent;padding:4px;min-width:0;cursor:pointer;color:inherit}
      .orb.active{border-color:var(--primary-color);border-radius:12px}.orb canvas{display:block;width:100%;aspect-ratio:1}.orb span{display:block;margin-top:8px;font-size:12px}
      label{display:flex;flex-direction:column;gap:6px;font-size:13px;font-weight:500;min-width:0}
      input,select,button{font:inherit;color:inherit;box-sizing:border-box}
      input:not([type=checkbox]),select{background:var(--secondary-background-color);border:1px solid var(--divider-color,#888);border-radius:6px;padding:10px;width:100%;min-width:0}
      button{border:1px solid var(--divider-color,#888);background:var(--card-background-color);border-radius:8px;padding:10px 14px;cursor:pointer}
      button.primary{background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:transparent}button:disabled{opacity:.5;cursor:default}
      .fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.rule{display:grid;grid-template-columns:1fr 1fr 1fr auto;gap:8px;margin:8px 0}
      .hint{color:var(--secondary-text-color);font-size:13px;margin:12px 0}.error{color:var(--error-color,#f44)}h2{font-size:18px;margin:0 0 16px}
      @media(max-width:600px){main{padding:10px}.panel{padding:10px}.orbs{gap:2px}.fields{grid-template-columns:1fr}.rule{grid-template-columns:1fr 1fr}.orb{padding:1px}}
    `;
    this.shadowRoot.append(style);
    const header=el("header");const menu=el("ha-menu-button");menu.hass=this._hass;menu.narrow=this._narrow;header.append(menu,el("h1","OrbDeck · Scene editor"));this.shadowRoot.append(header);
    this.main=el("main");this.shadowRoot.append(this.main);
    this.message=el("div","","hint");this.main.append(this.message);
    this.content=el("div");this.main.append(this.content);
    this.status("Loading OrbDeck…");
  }
  status(text,error=false){if(this.message){this.message.textContent=text;this.message.className=error?"hint error":"hint";}}
  async loadEntries(){try{this.entries=await this.ws("list");if(!this.entries.length){this.status("Add an OrbDeck integration in Settings first.");return;}this.entry=this.entries[0].id;await this.load();}catch(e){this.status(e.message||String(e),true);}}
  async load(preferred){this.busy=true;try{const result=await this.ws("load",{entry_id:this.entry});this.revision=result.revision;this.scenes=result.scenes;this.open(this.scenes.find(s=>s.id===preferred)||this.scenes[0]);this.status("Edit a scene, then save. Changes in this preview are not sent to the orbs.");}catch(e){this.status(e.message||String(e),true);}finally{this.busy=false;this.render();}}
  open(scene){this.draft=clone(scene);this.dirty=false;this.selectedSlot=1;this.samples.clear();}
  allowDiscard(){return !this.dirty||window.confirm("Discard unsaved changes?");}
  change(){this.dirty=true;this.redraw();if(this.saveButton)this.saveButton.disabled=this.busy;}
  selectControl(choices,value,fn){const s=el("select");for(const [v,label] of choices){const o=el("option",label);o.value=v;s.append(o);}s.value=value;s.addEventListener("change",()=>fn(s.value));return s;}
  field(parent,title,control){const l=el("label",title);l.append(control);parent.append(l);return control;}
  input(value,fn,type="text",attrs={}){const e=el("input");e.type=type;if(type==="checkbox")e.checked=!!value;else e.value=value??"";Object.assign(e,attrs);e.addEventListener("input",()=>fn(type==="checkbox"?e.checked:type==="number"?e.valueAsNumber:e.value));return e;}
  button(label,fn,primary=false){const b=el("button",label,primary?"primary":"");b.type="button";b.addEventListener("click",fn);return b;}
  render(){
    if(!this.content||!this.draft)return;
    this.content.replaceChildren();
    const bar=el("div",undefined,"bar");this.content.append(bar);
    this.field(bar,"Device",this.selectControl(this.entries.map(e=>[e.id,e.title]),this.entry,v=>{if(!this.busy&&this.allowDiscard()){this.entry=v;this.load();}else this.render();}));
    this.field(bar,"Scene",this.selectControl([...this.scenes.map(s=>[s.id,s.name]),...(this.draft.id===null?[["","New scene"]]:[])],this.draft.id??"",v=>{if(!this.busy&&this.allowDiscard()&&v){this.open(this.scenes.find(s=>s.id===v));}this.render();}));
    bar.append(this.button("New",()=>{if(this.busy||!this.allowDiscard())return;this.open({id:null,name:"",slots:Object.fromEntries([1,2,3,4,5].map(i=>[i,fresh()]))});this.dirty=true;this.render();}),
      this.button("Duplicate",()=>{if(this.busy)return;this.draft=clone(this.draft);this.draft.id=null;this.draft.name=(this.draft.name+" copy").slice(0,40);this.dirty=true;this.render();}));
    const preview=el("section",undefined,"panel");preview.append(el("h2","Live preview"));
    const grid=el("div",undefined,"orbs");this.canvases=[];
    for(let i=1;i<=5;i++){const b=this.button("",()=>{this.selectedSlot=i;this.render();});b.className="orb"+(i===this.selectedSlot?" active":"");const c=el("canvas");c.width=240;c.height=240;c.setAttribute("aria-label","Orb "+i);b.append(c,el("span","Orb "+i));grid.append(b);this.canvases.push(c);}
    preview.append(grid,el("p","Approximate display rendering · graph preview uses live samples collected in this browser, not Recorder history.","hint"));this.content.append(preview);
    const form=el("section",undefined,"panel");form.append(el("h2","Orb "+this.selectedSlot+" settings"));
    const fields=el("div",undefined,"fields");form.append(fields);this.content.append(form);
    const s=this.draft.slots[String(this.selectedSlot)];
    this.field(fields,"Scene name",this.input(this.draft.name,v=>{this.draft.name=v;this.change();},"text",{maxLength:40}));
    this.field(fields,"Widget type",this.selectControl(KINDS.map(k=>[k,k]),s.kind,v=>{s.kind=v;this.change();this.render();}));
    if(s.kind!=="disabled"){
      const ids=Object.keys(this._hass.states||{}).sort(), list=el("datalist");list.id="orbdeck-entities";
      for(const id of ids){const option=el("option");option.value=id;option.label=this._hass.states[id]?.attributes?.friendly_name||id;list.append(option);}
      const entity=this.input(s.entity_id,v=>{s.entity_id=v;this.change();});entity.setAttribute("list",list.id);this.field(fields,"HA entity",entity);form.append(list);
      for(const [key,title,max] of [["label","Label",10],["unit","Unit",7]])this.field(fields,title,this.input(s[key],v=>{s[key]=v;this.change();},"text",{maxLength:max}));
      this.field(fields,"Color",this.selectControl(Object.keys(COLORS).map(k=>[k,k]),s.color,v=>{s.color=v;this.change();}));
      if(s.kind!=="status")this.field(fields,"Decimal places",this.input(s.decimals,v=>{s.decimals=v;this.change();},"number",{min:0,max:4,step:1}));
      if(["gauge","progress","graph"].includes(s.kind))for(const [key,title] of [["minimum","Minimum"],["maximum","Maximum"]])this.field(fields,title,this.input(s[key],v=>{s[key]=v;this.change();},"number",{step:"any"}));
      if(s.kind==="graph"){this.field(fields,"Auto scale",this.input(s.graph_auto_scale,v=>{s.graph_auto_scale=v;this.change();},"checkbox"));this.field(fields,"Recorder window (min)",this.selectControl(PERIODS.map(p=>[p,p]),s.graph_minutes,v=>{s.graph_minutes=Number(v);this.change();}));}
      const status=s.kind==="status", rules=status?s.status_rules:s.threshold_rules;
      form.append(el("h2",status?"Status rules":"Color thresholds"));
      rules.forEach((rule,i)=>{const row=el("div",undefined,"rule");this.field(row,status?"State":"Threshold",this.input(status?rule.state:rule.threshold,v=>{rule[status?"state":"threshold"]=v;this.change();},status?"text":"number",status?{maxLength:64}:{step:"any"}));if(status)this.field(row,"Text",this.input(rule.text,v=>{rule.text=v;this.change();},"text",{maxLength:8}));this.field(row,"Color",this.selectControl(Object.keys(COLORS).map(k=>[k,k]),rule.color,v=>{rule.color=v;this.change();}));row.append(this.button("Remove",()=>{rules.splice(i,1);this.change();this.render();}));form.append(row);});
      const add=this.button("Add rule",()=>{rules.push(status?{state:"",text:"",color:"amber"}:{threshold:0,color:"amber"});this.change();this.render();});add.disabled=rules.length>=10;form.append(add);
    }
    const actions=el("div",undefined,"bar");this.saveButton=this.button("Save scene",()=>this.save(),true);this.saveButton.disabled=this.busy||!this.dirty;actions.append(this.saveButton,this.button("Reload / discard",()=>{if(!this.busy&&this.allowDiscard())this.load(this.draft.id);}));this.content.append(actions);this.redraw();
  }
  redraw(){
    if(!this.draft||!this.canvases||!this._hass)return;
    for(let i=1;i<=5;i++){const s=this.draft.slots[String(i)],state=this._hass.states?.[s.entity_id];let samples=[];
      if(s.kind==="graph"){let h=this.samples.get(s.entity_id)||{last:null,values:[]};if(finite(state?.state)&&state.last_updated!==h.last){h.last=state.last_updated;h.values.push(Number(state.state));h.values=h.values.slice(-32);}if(!finite(state?.state))h.values=[];this.samples.set(s.entity_id,h);samples=h.values;}
      draw(this.canvases[i-1],s,state,samples);
    }
  }
  async save(){
    if(this.busy||!this.dirty)return;this.busy=true;this.saveButton.disabled=true;this.status("Saving and reloading integration…");
    try{const result=await this.ws("save",{entry_id:this.entry,revision:this.revision,scene_id:this.draft.id,name:this.draft.name,slots:this.draft.slots});this.dirty=false;await this.load(result.scene_id);this.status(result.reloaded?"Scene saved.":"Scene saved, but integration reload failed. Check HA logs.",!result.reloaded);}
    catch(e){this.status(e.message||String(e),true);}finally{this.busy=false;if(this.saveButton)this.saveButton.disabled=!this.dirty;}
  }
}
if(!customElements.get("orbdeck-editor-panel"))customElements.define("orbdeck-editor-panel",OrbDeckEditor);
