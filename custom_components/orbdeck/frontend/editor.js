// Local OrbDeck editor. No external libraries or network requests outside HA.
const COLORS = {teal:"#35d6ca",green:"#67e878",amber:"#ffb030",red:"#ff5252",blue:"#62acff",white:"#eeeeee"};
const colorHex = value => COLORS[value] || (/^#[0-9a-f]{6}$/i.test(value||"")?value:COLORS.teal);
const colorArray = value => [1,3,5].map(i=>parseInt(colorHex(value).slice(i,i+2),16));
const rgbHex = rgb => "#"+rgb.map(v=>v.toString(16).padStart(2,"0")).join("").toUpperCase();
// The HA light wheel uses hue in degrees, saturation 0..1, value 0..255.
function rgbToHsv(rgb) {
  const [r,g,b]=rgb.map(v=>v/255), max=Math.max(r,g,b), min=Math.min(r,g,b), delta=max-min;
  let h=0;
  if(delta) {
    if(max===r) h=((g-b)/delta)%6;
    else if(max===g) h=(b-r)/delta+2;
    else h=(r-g)/delta+4;
    h=(h*60+360)%360;
  }
  return [h,max?delta/max:0,max*255];
}
function hsvToRgb([h,s,v]) {
  h=((h%360)+360)%360;
  s=Math.max(0,Math.min(1,s));v=Math.max(0,Math.min(255,v));
  const c=v*s,x=c*(1-Math.abs((h/60)%2-1)),m=v-c;
  const rgb=h<60?[c,x,0]:h<120?[x,c,0]:h<180?[0,c,x]:h<240?[0,x,c]:h<300?[x,0,c]:[c,0,x];
  return rgb.map(n=>Math.round(n+m));
}
let wheelLoad;
async function ensureColorWheel(){
  if(customElements.get("ha-hs-color-picker"))return;
  if(!wheelLoad)wheelLoad=(async()=>{
    // Load the same lazy module HA uses for its light more-info dialog.
    const helpers=await window.loadCardHelpers?.();
    if(typeof helpers?.importMoreInfoControl!=="function")throw Error("HA light control loader unavailable");
    helpers.importMoreInfoControl("light");
    let timer;
    try{
      await Promise.race([
        customElements.whenDefined("ha-hs-color-picker"),
        new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error("HA color wheel not loaded")),5000);})
      ]);
    }finally{clearTimeout(timer);}
  })().catch(err=>{wheelLoad=null;throw err;});
  await wheelLoad;
}
const EMPTY_LABELS = {no_data:"NO DATA",blank:"",disabled:"DISABLED"};
const KINDS = ["disabled","sensor","gauge","progress","status","graph"];
const PERIODS = [15,30,60,180,360,720,1440];
const KIND_NAMES = {disabled:"Disabled",sensor:"Sensor",gauge:"Gauge",progress:"Progress",status:"Status",graph:"Graph"};
const UNIT_GROUPS = [
  ["Temperature", ["°C","°F","K"]],
  ["Power & energy", ["W","kW","MW","Wh","kWh","MWh","BTU/h","BTU"]],
  ["Electrical", ["V","mV","A","mA","Hz","kHz","Ω"]],
  ["Air quality", ["ppm","ppb","µg/m³","mg/m³","g/m³","AQI"]],
  ["Pressure", ["Pa","hPa","kPa","mbar","bar","psi","inHg","mmHg"]],
  ["Length & distance", ["mm","cm","m","km","in","ft","yd","mi"]],
  ["Speed", ["m/s","km/h","mph","ft/s","kn"]],
  ["Volume & flow", ["ml","l","m³","gal","fl oz","l/min","m³/h","gal/min"]],
  ["Mass", ["mg","g","kg","oz","lb","t"]],
  ["Time", ["ms","s","min","h","d"]],
  ["Data & rate", ["B","KB","MB","GB","TB","KiB","MiB","GiB","bit/s","kbit/s","Mbit/s","Gb/s","MB/s"]],
  ["Other", ["%","lx","lm","dB","rpm","°","kcal","kJ"]]
];
// Firmware supports a bounded glyph set. Keep presets compatible with it.
const supportedUnits = UNIT_GROUPS.map(([name,units])=>[name,units.filter(u=>u.length<=7&&!u.includes("Ω"))]);
const presets = new Set(supportedUnits.flatMap(([,units])=>units));
const unitMode = unit => !unit ? "auto" : presets.has(unit) ? "preset" : "custom";
const validEntityId = id => /^[a-z0-9_]+\.[a-z0-9_]+$/.test(id||"");
let selectorLoad;
async function ensureSelector() {
  if(customElements.get("ha-selector"))return;
  if(!selectorLoad)selectorLoad=(async()=>{
    // HA's card-editor loader registers ha-form and ha-selector locally.
    if(typeof window.loadCardHelpers==="function")await window.loadCardHelpers();
    const card=customElements.get("hui-entities-card");
    if(card?.getConfigElement)await card.getConfigElement();
    if(!customElements.get("ha-selector"))throw Error("Native entity selector is not loaded");
  })().catch(err=>{selectorLoad=null;throw err;});
  await selectorLoad;
}
const fresh = () => ({kind:"disabled",empty_mode:"no_data",empty_text:"",entity_id:"",label:"",unit:"",color:"teal",decimals:1,minimum:0,maximum:100,graph_auto_scale:true,graph_minutes:60,threshold_rules:[],status_rules:[]});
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
  if(slot.kind==="disabled"){
    const mode=slot.empty_mode||"no_data";
    return {empty:mode==="custom"?pixel(slot.empty_text,8)||"CUSTOM":EMPTY_LABELS[mode]??"NO DATA",blank:mode==="blank"};
  }
  if(!validEntityId(slot.entity_id))return {empty:"NO ENTITY"};
  if(!state)return {empty:"NO DATA"};
  const raw=state?.state, number=finite(raw)?Number(raw):null;
  const label=pixel(slot.label||state?.attributes?.friendly_name||slot.entity_id,10)||"SENSOR";
  let color=slot.color;
  if(raw==null||raw==="unknown"||raw==="unavailable"||(["gauge","progress","graph"].includes(slot.kind)&&number===null))
    return {empty:false,stale:true,label,color:colorHex(color)};
  let val=valueText(raw,slot.decimals);
  if(slot.kind==="status") {
    const rule=slot.status_rules.find(r=>String(r.state).toLowerCase()===String(raw).toLowerCase());
    if(rule){color=rule.color;val=pixel(rule.text||raw,8);}
  } else if(number!==null) {
    for(const rule of [...slot.threshold_rules].sort((a,b)=>a.threshold-b.threshold))if(number>=Number(rule.threshold))color=rule.color;
  }
  const span=Number(slot.maximum)-Number(slot.minimum);
  return {label,value:val,unit:pixel(slot.unit||state?.attributes?.unit_of_measurement||"",7),color:colorHex(color),
    percent:span>0&&number!==null?Math.max(0,Math.min(100,Math.round((number-Number(slot.minimum))*100/span))):0,number};
}
function draw(canvas, slot, state, samples) {
  const x=canvas.getContext("2d");x.clearRect(0,0,240,240);
  x.fillStyle="#000";x.beginPath();x.arc(120,120,119,0,Math.PI*2);x.fill();
  const v=display(slot,state);
  if(v.blank)return;
  x.strokeStyle="#18232a";x.lineWidth=1;x.beginPath();x.arc(120,120,112,0,Math.PI*2);x.stroke();
  function text(s,y,size,color,max=170){x.fillStyle=color;x.textAlign="center";x.textBaseline="middle";x.font="bold "+size+"px monospace";while(x.measureText(s).width>max&&size>8)x.font="bold "+(--size)+"px monospace";x.fillText(s,120,y);}
  if(v.empty){text(v.empty,120,22,"#82919b");return;}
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
  constructor(){super();this.attachShadow({mode:"open"});this.entries=[];this.scenes=[];this.draft=null;this.selectedSlot=1;this.dirty=false;this.busy=false;this.samples=new Map();this.unitModes=new Map();this.numericOnly=new Map();}
  set hass(value){this._hass=value;if(!this.started&&this.isConnected){this.started=true;this.build();this.loadEntries();}
    if(this.entitySelector)this.entitySelector.hass=value;
    for(const picker of this.shadowRoot.querySelectorAll("ha-selector"))picker.hass=value;
    if(this.menuButton)this.menuButton.hass=value;
    this.redraw();}
  get hass(){return this._hass;}
  connectedCallback(){if(this._hass&&!this.started){this.started=true;this.build();this.loadEntries();}}
  disconnectedCallback(){this.started=false;}
  set narrow(value){this._narrow=value;if(this.menuButton)this.menuButton.narrow=value;}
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
      .fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px 16px;align-items:start}
      .field{display:flex;flex-direction:column;gap:7px;min-width:0;font-size:13px;font-weight:500}
      .field ha-selector{display:block;width:100%;min-width:0}
      .full{grid-column:1/-1}
      .scene-actions{display:flex;gap:8px;align-items:end;flex-wrap:wrap}
      .scene-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;align-items:end}
      .segments{display:flex;min-height:42px;border:1px solid var(--divider-color,#888);border-radius:8px;overflow:hidden}
      .segments button{flex:1;min-width:0;border:0;border-radius:0;padding:10px 4px;background:var(--secondary-background-color)}
      .segments button+button{border-left:1px solid var(--divider-color,#888)}
      .segments button[aria-pressed=true]{background:var(--primary-color);color:var(--text-primary-color,#fff);font-weight:600}
      .segments button:focus-visible{outline:2px solid var(--primary-text-color);outline-offset:-3px}
      .subheading{margin:24px 0 12px;font-size:15px;font-weight:600;border-top:1px solid var(--divider-color);padding-top:18px}
      .rule{display:grid;grid-template-columns:repeat(2,minmax(0,1fr)) auto;gap:12px;margin:12px 0;align-items:end}
      .rule.status-rule{grid-template-columns:repeat(3,minmax(0,1fr)) auto}
      .helper{font-size:12px;font-weight:400;color:var(--secondary-text-color);line-height:1.45}
      .orb.active{background:color-mix(in srgb,var(--primary-color) 7%,transparent)!important}
      .orb .orb-meta{color:var(--secondary-text-color);font-size:11px;margin-top:3px}
      .check-row{display:flex;flex-direction:row;justify-content:flex-start;align-items:center;align-self:start;gap:8px;min-height:24px;font-weight:400;text-align:left;width:fit-content}
      .scene-heading{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:16px}
      .scene-heading h2{margin:0}
      .color-control{min-width:0;display:flex;align-items:center;gap:8px;min-height:42px}
      .color-button{display:flex;align-items:center;gap:12px;width:100%;min-width:0;text-align:left;min-height:42px;background:var(--secondary-background-color)}
      .color-swatch{display:block;width:26px;height:26px;flex:none;border-radius:50%;border:1px solid var(--divider-color,#888)}
      .color-code{font-variant-numeric:tabular-nums;font-family:monospace;font-size:13px}
      .color-button .color-edit{margin-left:auto;color:var(--secondary-text-color);font-size:12px}
      .color-dialog{color:var(--primary-text-color);background:var(--card-background-color,#202020);border:1px solid var(--divider-color,#444);border-radius:20px;padding:24px;width:min(350px,calc(100vw - 32px));max-height:calc(100dvh - 32px);box-sizing:border-box;overflow:auto;box-shadow:0 12px 40px #0006}
      .color-dialog::backdrop{background:#0008}
      .color-dialog h2{margin:0 0 20px}
      .wheel-host{display:flex;align-items:center;justify-content:center;min-height:48px;margin:6px auto 20px;width:min(100%,264px)}
      .wheel-host ha-hs-color-picker{width:100%;aspect-ratio:1;touch-action:none}
      .color-dialog .color-value{display:flex;align-items:center;gap:12px}
      .color-dialog .color-value input{flex:1;min-width:0;font-family:monospace}
      .color-dialog input[type=range]{padding:0;border:0;accent-color:var(--primary-color)}
      .color-dialog .color-brightness{margin:16px 0}
      .color-dialog .swatches{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin:16px 0 20px}
      .color-dialog .swatches button{width:100%;aspect-ratio:1;border-radius:50%;padding:0;border:1px solid var(--divider-color,#888)}
      .color-dialog .swatches button[aria-pressed=true]{outline:2px solid var(--primary-text-color);outline-offset:3px}
      .color-dialog .dialog-actions{display:flex;justify-content:flex-end;gap:10px;margin-top:20px}
      .color-dialog input[aria-invalid=true]{border-color:var(--error-color,#f44)}
      .check-row input{width:auto;margin:0}
      .unit-stack{display:flex;flex-direction:column;gap:8px}
      .actions{position:sticky;bottom:0;background:var(--primary-background-color);padding:12px 0;z-index:1;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
      .actions .helper{margin-left:auto}
      select optgroup{font-weight:600}
      .hint{color:var(--secondary-text-color);font-size:13px;margin:12px 0}.error{color:var(--error-color,#f44)}h2{font-size:18px;margin:0 0 16px}
      @media(max-width:600px){main{padding:10px}.panel{padding:10px}.orbs{gap:2px}.fields,.scene-fields{grid-template-columns:1fr}.rule,.rule.status-rule{grid-template-columns:1fr 1fr}.orb{padding:1px}}
    `;
    this.shadowRoot.append(style);
    const header=el("header");const menu=el("ha-menu-button");this.menuButton=menu;menu.hass=this._hass;menu.narrow=this._narrow;header.append(menu,el("h1","OrbDeck · Scene editor"));this.shadowRoot.append(header);
    this.main=el("main");this.shadowRoot.append(this.main);
    this.message=el("div","","hint");this.main.append(this.message);
    this.content=el("div");this.main.append(this.content);
    this.status("Loading OrbDeck…");
  }
  status(text,error=false){if(this.message){this.message.textContent=text;this.message.className=error?"hint error":"hint";}}
  async loadEntries(){try{this.entries=await this.ws("list");if(!this.entries.length){this.status("Add an OrbDeck integration in Settings first.");return;}this.entry=this.entries[0].id;await this.load();}catch(e){this.status(e.message||String(e),true);}}
  async load(preferred){this.busy=true;try{const result=await this.ws("load",{entry_id:this.entry});this.revision=result.revision;this.extendedWidgets=result.extended_widgets;this.scenes=result.scenes;this.open(this.scenes.find(s=>s.id===preferred)||this.scenes[0]);this.status("Edit a scene, then save. Changes in this preview are not sent to the orbs.");}catch(e){this.status(e.message||String(e),true);}finally{this.busy=false;this.render();}}
  open(scene){this.draft=clone(scene);this.dirty=false;this.selectedSlot=1;this.samples.clear();this.unitModes.clear();this.numericOnly.clear();}
  allowDiscard(){return !this.dirty||window.confirm("Discard unsaved changes?");}
  change(){this.dirty=true;this.redraw();if(this.saveButton)this.saveButton.disabled=this.busy;}
  selectControl(choices,value,fn){const s=el("select");for(const [v,label] of choices){const o=el("option",label);o.value=v;s.append(o);}s.value=value;s.addEventListener("change",()=>fn(s.value));return s;}
  field(parent,title,control,help="",full=false){
    const l=el("label",title,"field"+(full?" full":""));l.append(control);
    if(help)l.append(el("span",help,"helper"));parent.append(l);return control;
  }
  entityField(parent,s){
    const wrap=el("div",undefined,"field full");parent.append(wrap);
    const numeric=["gauge","progress","graph"].includes(s.kind);
    const onlyNumeric=this.numericOnly.get(this.selectedSlot)??numeric;
    const host=el("div");wrap.append(host);
    const mount=()=>{
      if(!host.isConnected)return;
      host.replaceChildren();
      const picker=el("ha-selector");picker.hass=this._hass;picker.label="Source entity";
      picker.value=s.entity_id||undefined;picker.required=true;
      const include=onlyNumeric?Object.entries(this._hass.states||{}).filter(([id,state])=>
        id===s.entity_id||finite(state.state)||(["unknown","unavailable"].includes(state.state)&&
          ["sensor","number","input_number","counter"].includes(id.split(".")[0]))).map(([id])=>id):undefined;
      picker.selector={entity:include?{include_entities:include}:{}};
      picker.addEventListener("value-changed",e=>{
        e.stopPropagation();const value=typeof e.detail?.value==="string"?e.detail.value:"";
        if(value===s.entity_id)return;
        s.entity_id=value;this.change();this.render();
      });
      this.entitySelector=picker;host.append(picker);
    };
    if(customElements.get("ha-selector")){host.textContent="Loading entity selector…";queueMicrotask(mount);}
    else {
      host.textContent="Loading Home Assistant entity picker…";
      ensureSelector().then(mount).catch(()=>{
        if(!host.isConnected)return;
        host.replaceChildren();
        this.field(host,"Source entity ID",this.input(s.entity_id,v=>{s.entity_id=v;this.change();}),"Native picker unavailable. Enter the complete entity ID or retry.");
        host.append(this.button("Retry native picker",()=>this.render()));
      });
    }
    const check=el("label",undefined,"check-row");check.append(this.input(onlyNumeric,v=>{this.numericOnly.set(this.selectedSlot,v);this.render();},"checkbox"),el("span","Show numeric sources only"));wrap.append(check);
    wrap.append(el("span","Search by entity name or ID. Numeric widgets require a numeric state.","helper"));
  }
  unitField(parent,s){
    const stack=el("div",undefined,"unit-stack");
    const mode=this.unitModes.get(this.selectedSlot)??unitMode(s.unit);
    const autoLabel=()=>this._hass.states?.[s.entity_id]?.attributes?.unit_of_measurement||"no unit";
    const choice=this.selectControl([["auto","Auto from entity ("+autoLabel()+")"],["preset","Choose preset"],["custom","Custom text"]],mode,v=>{
      this.unitModes.set(this.selectedSlot,v);
      const current=this._hass.states?.[s.entity_id]?.attributes?.unit_of_measurement;
      if(v==="auto")s.unit="";
      else if(v==="preset")s.unit=presets.has(s.unit)?s.unit:presets.has(current)?current:"%";
      this.change();this.render();
    });
    this.autoUnitOption=choice.options[0];stack.append(choice);
    if(mode==="preset"){
      const select=el("select");
      select.setAttribute("aria-label","Preset unit");
      const sourceUnit=this._hass.states?.[s.entity_id]?.attributes?.unit_of_measurement;
      const groups=[...supportedUnits].sort((a,b)=>Number(b[1].includes(sourceUnit))-Number(a[1].includes(sourceUnit)));
      for(const [name,units] of groups){const group=el("optgroup");group.label=name+(units.includes(sourceUnit)?" · entity unit":"");for(const unit of units){const o=el("option",unit);o.value=unit;group.append(o);}select.append(group);}
      select.value=s.unit;select.addEventListener("change",()=>{s.unit=select.value;this.change();});stack.append(select);
    }else if(mode==="custom"){
      const input=this.input(s.unit,v=>{s.unit=v;this.change();},"text",{maxLength:7,placeholder:"e.g. RPM"});
      input.setAttribute("aria-label","Custom display unit");stack.append(input);
    }
    this.field(parent,"Display unit",stack,"Auto uses the selected entity’s unit. Presets and custom text only change the label, not the value (max. 7 glyphs).");
  }
  colorControl(value,onChange){
    const wrap=el("div",undefined,"color-control");
    const swatch=el("span",undefined,"color-swatch");
    const code=el("span",colorHex(value).toUpperCase(),"color-code");
    swatch.style.backgroundColor=colorHex(value);
    let current=value;
    const update=hex=>{current=hex;swatch.style.backgroundColor=colorHex(hex);code.textContent=colorHex(hex).toUpperCase();onChange(hex);};
    const button=this.button("",()=>this.openColorDialog(current,update,button));
    button.className="color-button";button.setAttribute("aria-haspopup","dialog");
    button.append(swatch,code,el("span","Edit","color-edit"));wrap.append(button);
    return wrap;
  }
  openColorDialog(original,onChange,trigger){
    if(this.busy||this.shadowRoot.querySelector("dialog[open]"))return;
    const priorDirty=this.dirty;
    let committed=colorHex(original).toUpperCase(), hsv=rgbToHsv(colorArray(committed));
    let wheel, accepted=false, previewed=false;
    const dialog=el("dialog",undefined,"color-dialog");
    dialog.setAttribute("aria-label","Choose accent color");
    dialog.append(el("h2","Choose color"));
    const host=el("div","Loading Home Assistant color wheel…","wheel-host");
    dialog.append(host);
    const swatch=el("span",undefined,"color-swatch");
    const field=el("div",undefined,"color-value");
    const hex=el("input");hex.type="text";hex.maxLength=7;hex.spellcheck=false;hex.setAttribute("aria-label","HEX color (#RRGGBB)");
    field.append(swatch,hex);dialog.append(field);
    const brightnessLabel=el("label",undefined,"color-brightness");
    const brightnessText=el("span");const brightness=el("input");brightness.type="range";brightness.min="0";brightness.max="255";brightness.step="1";
    brightnessLabel.append(brightnessText,brightness);dialog.append(brightnessLabel);
    const swatches=el("div",undefined,"swatches");
    const quick=[...Object.values(COLORS),"#FF8C00","#FFFF00","#00CCFF","#A855F7","#FF80C0","#000000"];
    const choices=[];
    for(const color of quick){
      const b=this.button("",()=>setHex(color));b.style.backgroundColor=color;
      b.setAttribute("aria-label","Choose "+color.toUpperCase());b.title=color.toUpperCase();
      choices.push([b,color.toUpperCase()]);swatches.append(b);
    }
    dialog.append(swatches);
    const actions=el("div",undefined,"dialog-actions");
    const cancel=this.button("Cancel",()=>dialog.close());
    const apply=this.button("Apply",()=>{accepted=true;dialog.close();},true);
    actions.append(cancel,apply);dialog.append(actions);
    const preview=value=>{previewed=true;onChange(value);};
    function syncHex(value,updateWheel=true){
      committed=value.toUpperCase();swatch.style.backgroundColor=committed;
      hex.value=committed;hex.setAttribute("aria-invalid","false");apply.disabled=false;
      brightness.value=String(Math.round(hsv[2]));
      brightnessText.textContent="Color brightness · "+Math.round(hsv[2]/255*100)+"%";
      for(const [b,c] of choices)b.setAttribute("aria-pressed",String(c===committed));
      if(wheel&&updateWheel){wheel.value=hsv.slice(0,2);wheel.colorBrightness=hsv[2];}
    }
    function setHex(value){
      hsv=rgbToHsv(colorArray(value));syncHex(value);preview(committed);
    }
    function setHsv(updateWheel=true){
      syncHex(rgbHex(hsvToRgb(hsv)),updateWheel);preview(committed);
    }
    hex.addEventListener("input",()=>{
      const v=hex.value.trim();
      const valid=/^#[0-9a-f]{6}$/i.test(v);
      hex.setAttribute("aria-invalid",String(!valid));apply.disabled=!valid;
      if(valid)setHex(v);
    });
    brightness.addEventListener("input",()=>{hsv[2]=Number(brightness.value);setHsv();});
    dialog.addEventListener("close",()=>{
      if(!accepted&&previewed){onChange(original);this.dirty=priorDirty;if(this.saveButton)this.saveButton.disabled=this.busy||!priorDirty;}
      dialog.remove();if(trigger.isConnected)trigger.focus();
    },{once:true});
    this.shadowRoot.append(dialog);
    syncHex(committed);
    dialog.showModal();
    ensureColorWheel().then(()=>{
      if(!dialog.isConnected||!dialog.open)return;
      host.replaceChildren();
      wheel=el("ha-hs-color-picker");wheel.value=hsv.slice(0,2);wheel.colorBrightness=hsv[2];
      wheel.renderSize=264;
      wheel.addEventListener("cursor-moved",e=>{
        e.stopPropagation();
        const hs=e.detail?.value;
        // Intermediate drag values affect only the unsaved scene preview.
        if(Array.isArray(hs)&&hs.length===2&&hs.every(Number.isFinite)){
          const value=rgbHex(hsvToRgb([hs[0],hs[1],hsv[2]]));
          swatch.style.backgroundColor=value;hex.value=value;preview(value);
        }else{
          syncHex(committed,false);
          if(previewed)preview(committed);
        }
      });
      wheel.addEventListener("value-changed",e=>{
        e.stopPropagation();const hs=e.detail?.value;
        if(!Array.isArray(hs)||hs.length!==2||!hs.every(Number.isFinite))return;
        hsv=[hs[0],hs[1],hsv[2]];setHsv();
      });
      host.append(wheel);
    }).catch(()=>{
      if(dialog.isConnected&&dialog.open)host.textContent="HA color wheel unavailable. Use HEX, brightness or a preset.";
    });
  }
  decimalField(parent,s){
    const wrap=el("div",undefined,"field");
    wrap.append(el("span","Decimal places"));
    const group=el("div",undefined,"segments");group.setAttribute("role","group");group.setAttribute("aria-label","Decimal places");
    for(let n=0;n<=4;n++){const b=this.button(String(n),()=>{
      s.decimals=n;for(const child of group.children)child.setAttribute("aria-pressed",String(child===b));this.change();
    });b.setAttribute("aria-pressed",String(Number(s.decimals)===n));group.append(b);}
    wrap.append(group,el("span","Precision is reduced automatically if a value exceeds eight glyphs.","helper"));parent.append(wrap);
  }
  input(value,fn,type="text",attrs={}){const e=el("input");e.type=type;if(type==="checkbox")e.checked=!!value;else e.value=value??"";Object.assign(e,attrs);e.addEventListener("input",()=>fn(type==="checkbox"?e.checked:type==="number"?e.valueAsNumber:e.value));return e;}
  button(label,fn,primary=false){const b=el("button",label,primary?"primary":"");b.type="button";b.addEventListener("click",fn);return b;}
  render(){
    if(!this.content||!this.draft)return;
    this.content.replaceChildren();this.entitySelector=null;this.autoUnitOption=null;
    const scenePanel=el("section",undefined,"panel");const sceneHeading=el("div",undefined,"scene-heading");sceneHeading.append(el("h2","Scene"));scenePanel.append(sceneHeading);
    const bar=el("div",undefined,"scene-fields");scenePanel.append(bar);this.content.append(scenePanel);
    this.field(bar,"Device",this.selectControl(this.entries.map(e=>[e.id,e.title]),this.entry,v=>{if(!this.busy&&this.allowDiscard()){this.entry=v;this.load();}else this.render();}));
    this.field(bar,"Scene",this.selectControl([...this.scenes.map(s=>[s.id,s.name]),...(this.draft.id===null?[["","New scene"]]:[])],this.draft.id??"",v=>{if(!this.busy&&this.allowDiscard()&&v){this.open(this.scenes.find(s=>s.id===v));}this.render();}));
    this.field(bar,"Scene name",this.input(this.draft.name,v=>{this.draft.name=v;this.change();},"text",{maxLength:40,placeholder:"e.g. Office"}),"Name of the entire five-orb layout.",true);
    const sceneActions=el("div",undefined,"scene-actions");sceneHeading.append(sceneActions);
    sceneActions.append(this.button("New scene",()=>{if(this.busy||!this.allowDiscard())return;this.open({id:null,name:"",slots:Object.fromEntries([1,2,3,4,5].map(i=>[i,fresh()]))});this.dirty=true;this.render();}),
      this.button("Duplicate scene",()=>{if(this.busy)return;this.draft=clone(this.draft);this.draft.id=null;this.draft.name=(this.draft.name+" copy").slice(0,40);this.dirty=true;this.render();}));
    const preview=el("section",undefined,"panel");preview.append(el("h2","Live preview"));
    const grid=el("div",undefined,"orbs");this.canvases=[];
    for(let i=1;i<=5;i++){const b=this.button("",()=>{this.selectedSlot=i;this.render();});b.className="orb"+(i===this.selectedSlot?" active":"");const c=el("canvas");c.width=240;c.height=240;c.setAttribute("aria-label","Orb "+i);b.setAttribute("aria-pressed",String(i===this.selectedSlot));b.append(c,el("span","Orb "+i),el("span",KIND_NAMES[this.draft.slots[String(i)].kind],"orb-meta"));grid.append(b);this.canvases.push(c);}
    preview.append(grid,el("p","Approximate display rendering · graph preview uses live samples collected in this browser, not Recorder history.","hint"));this.content.append(preview);
    const form=el("section",undefined,"panel");form.append(el("h2","Orb "+this.selectedSlot+" settings"));
    const fields=el("div",undefined,"fields");form.append(fields);this.content.append(form);
    const s=this.draft.slots[String(this.selectedSlot)];
    this.field(fields,"Widget type",this.selectControl(KINDS.map(k=>[k,KIND_NAMES[k]]),s.kind,v=>{s.kind=v;this.numericOnly.delete(this.selectedSlot);this.change();this.render();}),"Choose how this orb displays data.",true);
    if(!this.extendedWidgets)form.append(el("p","Update OrbDeck firmware for exact RGB colors and configurable empty displays. Older firmware uses the nearest original color and NO DATA.","hint"));
    if(s.kind==="disabled"){
      this.field(fields,"Empty display",this.selectControl([["no_data","NO DATA"],["blank","Black screen"],["disabled","DISABLED"],["custom","Custom text"]],s.empty_mode||"no_data",v=>{s.empty_mode=v;this.change();this.render();}),"Only applies to this disabled slot in this scene. Black is software blanking, not a backlight power-off.",true);
      if(s.empty_mode==="custom")this.field(fields,"Empty display text",this.input(s.empty_text||"",v=>{s.empty_text=v;this.change();},"text",{maxLength:8}),"Up to eight display glyphs.",true);
    }else{
      this.entityField(fields,s);
      this.field(fields,"Display label",this.input(s.label,v=>{s.label=v;this.change();},"text",{maxLength:10,placeholder:"Auto from entity name"}),"Text above the value (max. 10 glyphs). Leave blank to use the entity name.");
      this.unitField(fields,s);
      this.field(fields,"Base accent color",this.colorControl(s.color,v=>{s.color=v;this.change();}),"Used when no color or status rule matches.");
      if(s.kind!=="status")this.decimalField(fields,s);
      if(["gauge","progress","graph"].includes(s.kind))for(const [key,title] of [["minimum","Minimum"],["maximum","Maximum"]])this.field(fields,title,this.input(s[key],v=>{s[key]=v;this.change();},"number",{step:"any"}));
      if(s.kind==="graph"){this.field(fields,"Auto scale",this.input(s.graph_auto_scale,v=>{s.graph_auto_scale=v;this.change();},"checkbox"));this.field(fields,"Recorder window (min)",this.selectControl(PERIODS.map(p=>[p,p]),s.graph_minutes,v=>{s.graph_minutes=Number(v);this.change();}));}
      const status=s.kind==="status", rules=status?s.status_rules:s.threshold_rules;
      form.append(el("h3",status?"Status mappings":"Color thresholds","subheading"),el("p",status?"Match an exact HA state and optionally replace its displayed text.":"Choose a color when the raw sensor value reaches a threshold. The highest matching threshold wins.","helper"));
      rules.forEach((rule,i)=>{const row=el("div",undefined,"rule"+(status?" status-rule":""));this.field(row,status?"HA state":"From value",this.input(status?rule.state:rule.threshold,v=>{rule[status?"state":"threshold"]=v;this.change();},status?"text":"number",status?{maxLength:64}:{step:"any"}));if(status)this.field(row,"Display text",this.input(rule.text,v=>{rule.text=v;this.change();},"text",{maxLength:8}));this.field(row,"Color",this.colorControl(rule.color,v=>{rule.color=v;this.change();}));row.append(this.button("Remove",()=>{rules.splice(i,1);this.change();this.render();}));form.append(row);});
      const add=this.button("Add rule",()=>{rules.push(status?{state:"",text:"",color:"amber"}:{threshold:0,color:"amber"});this.change();this.render();});add.disabled=rules.length>=10;form.append(add);
    }
    const actions=el("div",undefined,"actions");this.saveButton=this.button("Save scene",()=>this.save(),true);this.saveButton.disabled=this.busy||!this.dirty;actions.append(this.saveButton,this.button("Reload / discard",()=>{if(!this.busy&&this.allowDiscard())this.load(this.draft.id);}));actions.append(el("span","Changes are applied only after saving.","helper"));this.content.append(actions);this.redraw();
  }
  redraw(){
    if(!this.draft||!this.canvases||!this._hass)return;
    if(this.autoUnitOption){const s=this.draft.slots[String(this.selectedSlot)];this.autoUnitOption.textContent="Auto from entity ("+(this._hass.states?.[s.entity_id]?.attributes?.unit_of_measurement||"no unit")+")";}
    for(let i=1;i<=5;i++){const s=this.draft.slots[String(i)],state=this._hass.states?.[s.entity_id];let samples=[];
      if(s.kind==="graph"){let h=this.samples.get(s.entity_id)||{last:null,values:[]};if(finite(state?.state)&&state.last_updated!==h.last){h.last=state.last_updated;h.values.push(Number(state.state));h.values=h.values.slice(-32);}if(!finite(state?.state))h.values=[];this.samples.set(s.entity_id,h);samples=h.values;}
      draw(this.canvases[i-1],s,state,samples);
    }
  }
  async save(){
    if(this.busy||!this.dirty)return;
    for(const [i,s] of Object.entries(this.draft.slots)){if(s.kind!=="disabled"&&!validEntityId(s.entity_id)){this.status("Orb "+i+": select a valid source entity.",true);return;}}
    this.busy=true;this.saveButton.disabled=true;this.status("Saving and reloading integration…");
    try{const result=await this.ws("save",{entry_id:this.entry,revision:this.revision,scene_id:this.draft.id,name:this.draft.name,slots:this.draft.slots});this.dirty=false;await this.load(result.scene_id);this.status(result.reloaded?"Scene saved.":"Scene saved, but integration reload failed. Check HA logs.",!result.reloaded);}
    catch(e){this.status(e.message||String(e),true);}finally{this.busy=false;if(this.saveButton)this.saveButton.disabled=!this.dirty;}
  }
}
if(!customElements.get("orbdeck-editor-panel"))customElements.define("orbdeck-editor-panel",OrbDeckEditor);
