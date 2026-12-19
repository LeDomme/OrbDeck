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
const WIDGET_GROUPS = [
  ["",["disabled"]],
  ["Values & status",["sensor","large","status","text"]],
  ["Data visualization",["gauge","progress","graph"]],
  ["Time & environment",["date","calendar","weather","analog","countdown"]],
  ["Multi-Orb",["span_value","span_text","span_progress","span_graph"]]
];
const KINDS = WIDGET_GROUPS.flatMap(([,kinds])=>kinds);
const MULTI_ORB_KINDS=["span_progress","span_text","span_value","span_graph"];
const PERIODS = [15,30,60,180,360,720,1440];
const KIND_NAMES = {disabled:"Disabled",sensor:"Sensor",gauge:"Gauge",progress:"Progress",status:"Status",graph:"Graph",weather:"Weather",date:"Date",calendar:"Calendar",large:"Large value",span_progress:"Multi-Orb Progress",span_text:"Multi-Orb Text",span_value:"Multi-Orb Value",span_graph:"Multi-Orb Graph",text:"Text",analog:"Analog Clock",countdown:"Countdown"};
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
const validEntityId = id => typeof id==="string"&&id.length<=255&&/^[a-z0-9_]+\.[a-z0-9_]+$/.test(id);
const errorOrb = message => Number(/^Orb ([1-5]):/.exec(String(message||""))?.[1]||0);
let selectorLoad;
async function ensureSelector() {
  if(customElements.get("ha-selector"))return;
  if(!selectorLoad)selectorLoad=(async()=>{
    // HA's card-editor loader registers ha-form and ha-selector locally.
    if(typeof window.loadCardHelpers==="function")await window.loadCardHelpers();
    const card=customElements.get("hui-entities-card");
    if(card?.getConfigElement)await card.getConfigElement();
    if(!customElements.get("ha-selector"))throw Error("Native Home Assistant selector is not loaded");
  })().catch(err=>{selectorLoad=null;throw err;});
  await selectorLoad;
}
const WEATHER_PERIODS = [["current","Current"],["today","Today"],["tomorrow","Tomorrow"],["day_after","Day after tomorrow"]];
const FORECAST_LABELS = {today:"TODAY",tomorrow:"TOMORROW",day_after:"DAY +2"};
const DATE_LANGUAGES = [["auto","Home Assistant language"],["en","English"],["de","Deutsch"]];
const DATE_WEEKDAYS = {"en":["MONDAY","TUESDAY","WEDNESDAY","THURSDAY","FRIDAY","SATURDAY","SUNDAY"],"de":["MONTAG","DIENSTAG","MITTWOCH","DONNERSTAG","FREITAG","SAMSTAG","SONNTAG"],"fr":["LUNDI","MARDI","MERCREDI","JEUDI","VENDREDI","SAMEDI","DIMANCHE"],"es":["LUNES","MARTES","MIERCOLES","JUEVES","VIERNES","SABADO","DOMINGO"],"it":["LUNEDI","MARTEDI","MERCOLEDI","GIOVEDI","VENERDI","SABATO","DOMENICA"],"nl":["MAANDAG","DINSDAG","WOENSDAG","DONDERDAG","VRIJDAG","ZATERDAG","ZONDAG"],"pl":["PONIEDZ.","WTOREK","SRODA","CZWARTEK","PIATEK","SOBOTA","NIEDZIELA"]};
const DATE_MONTHS = {"en":["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"],"de":["JAN","FEB","MÄR","APR","MAI","JUN","JUL","AUG","SEP","OKT","NOV","DEZ"],"fr":["JAN","FEV","MAR","AVR","MAI","JUN","JUL","AOU","SEP","OCT","NOV","DEC"],"es":["ENE","FEB","MAR","ABR","MAY","JUN","JUL","AGO","SEP","OCT","NOV","DIC"],"it":["GEN","FEB","MAR","APR","MAG","GIU","LUG","AGO","SET","OTT","NOV","DIC"],"nl":["JAN","FEB","MRT","APR","MEI","JUN","JUL","AUG","SEP","OKT","NOV","DEC"],"pl":["STY","LUT","MAR","KWI","MAJ","CZE","LIP","SIE","WRZ","PAZ","LIS","GRU"]};
const DATE_WEEK_PREFIXES = {"en":"W","de":"KW","fr":"S","es":"S","it":"S","nl":"W","pl":"T"};
const WIDGET_ICON_CHOICES = [["none","None"],["temperature","Temperature"],["humidity","Humidity"],["power","Power"],["battery","Battery"],["wifi","Wi-Fi"],["computer","Computer"],["server","Server"],["printer","3D printer"],["fan","Fan"],["light","Light"],["water","Water"],["air","Air quality"]];
const mdiSlot=s=>s?.kind==="sensor"&&typeof s.icon==="string"&&s.icon.startsWith("mdi:");
const validMdiName=name=>typeof name==="string"&&name.length<=68&&/^mdi:[a-z0-9][a-z0-9-]{0,62}$/.test(name);
const validMdiMask=mask=>Array.isArray(mask)&&mask.length===72&&mask.every(v=>Number.isInteger(v)&&v>=0&&v<=255)&&mask.some(v=>v!==0);
const WIDGET_ICONS = [[0,992,556,544,672,684,672,672,1004,2032,1712,3224,1712,1904,992,128],[0,0,0,4096,14434,14434,31748,31748,65032,65032,65040,31766,14374,0,0,0],[0,124,248,496,992,1984,3968,8184,4088,496,992,960,1920,1792,3584,0],[0,0,0,0,32764,16388,24564,24566,24566,24566,24564,16388,32764,0,0,0],[0,0,2016,14364,24582,32769,4080,14364,8196,960,1056,0,128,448,128,0],[0,0,32766,16386,16386,16386,16386,16386,16386,16386,16386,32766,384,384,4080,0],[0,32766,22770,22770,32766,0,32766,22770,22770,32766,0,32766,22770,22770,32766,0],[0,32766,16386,17346,17346,24570,17346,16770,16514,16706,16930,18418,24570,16386,32766,0],[0,32,112,248,7416,16120,32752,16320,8188,1022,2047,4030,3996,3968,1792,512],[0,128,2032,3960,3096,3096,6156,3096,3096,4088,2032,992,0,992,0,448],[0,0,0,256,896,896,1984,1984,4064,4064,4064,1984,896,0,0,0],[0,0,8,22,32740,0,8,22,32740,0,8,22,32740,0,0,0]];
const fresh = () => ({kind:"disabled",icon:"none",weather_period:"current",date_language:"auto",date_view:"full",calendar_view:"next",calendar_period:"today",clock_timezone:"local",clock_seconds:true,empty_mode:"no_data",empty_text:"",entity_id:"",label:"",unit:"",color:"teal",decimals:1,minimum:0,maximum:100,graph_auto_scale:true,graph_minutes:60,threshold_rules:[],status_rules:[]});
const clone = x => JSON.parse(JSON.stringify(x));
// Built-in recipes contain only portable widget settings and source roles.
// A role can feed multiple slots; never derive real entity IDs from names.
const SCENE_TEMPLATES=[
  {
    id:"climate",name:"Room climate",description:"Temperature, humidity, CO₂, temperature history and date.",
    sources:[
      {id:"temperature",name:"Room temperature",hint:"Numeric temperature sensor"},
      {id:"humidity",name:"Humidity",hint:"Numeric humidity sensor"},
      {id:"co2",name:"Carbon dioxide (CO₂)",hint:"Numeric CO₂ sensor"}
    ],
    slots:[
      {name:"Temperature",source:"temperature",settings:{kind:"sensor",label:"TEMP",icon:"temperature",color:"blue"}},
      {name:"Humidity",source:"humidity",settings:{kind:"sensor",label:"HUMIDITY",icon:"humidity",color:"teal"}},
      {name:"CO₂",source:"co2",settings:{kind:"sensor",label:"CO2",icon:"air",color:"amber",decimals:0}},
      {name:"Temperature history",source:"temperature",settings:{kind:"graph",label:"TEMP TREND",color:"blue"}},
      {name:"Date",settings:{kind:"date",color:"white"}}
    ]
  },
  {
    id:"weather",name:"Weather",description:"Current conditions and three daily forecasts with the date.",
    sources:[{id:"weather",name:"Weather entity",domain:"weather",hint:"Used for all four weather orbs; forecasts depend on the provider"}],
    slots:[
      {name:"Current conditions",source:"weather",settings:{kind:"weather",weather_period:"current",color:"teal"}},
      {name:"Today",source:"weather",settings:{kind:"weather",weather_period:"today",color:"blue"}},
      {name:"Tomorrow",source:"weather",settings:{kind:"weather",weather_period:"tomorrow",color:"blue"}},
      {name:"Day after tomorrow",source:"weather",settings:{kind:"weather",weather_period:"day_after",color:"blue"}},
      {name:"Date",settings:{kind:"date",color:"white"}}
    ]
  },
  {
    id:"energy",name:"Energy",description:"Power, energy, solar production, battery charge and power history.",
    sources:[
      {id:"power",name:"Current power",hint:"Numeric power sensor"},
      {id:"energy",name:"Energy consumption",hint:"Numeric energy sensor"},
      {id:"solar",name:"Solar production",hint:"Numeric solar power sensor"},
      {id:"battery",name:"Battery charge",hint:"Numeric percentage (0–100)"}
    ],
    slots:[
      {name:"Power",source:"power",settings:{kind:"sensor",label:"POWER",icon:"power",color:"teal"}},
      {name:"Energy",source:"energy",settings:{kind:"sensor",label:"ENERGY",icon:"power",color:"green"}},
      {name:"Solar production",source:"solar",settings:{kind:"sensor",label:"SOLAR",icon:"power",color:"amber"}},
      {name:"Battery charge",source:"battery",settings:{kind:"progress",label:"BATTERY",color:"green",decimals:0,minimum:0,maximum:100}},
      {name:"Power history",source:"power",settings:{kind:"graph",label:"PWR TREND",color:"teal"}}
    ]
  },
  {
    id:"printing",name:"3D printing",description:"Print progress, printer state, nozzle and bed temperatures, and time remaining.",
    sources:[
      {id:"progress",name:"Print progress",hint:"Numeric percentage (0–100)"},
      {id:"status",name:"Printer status",hint:"An entity reporting the printer's state"},
      {id:"nozzle",name:"Nozzle temperature",hint:"Numeric temperature sensor"},
      {id:"bed",name:"Bed temperature",hint:"Numeric temperature sensor"},
      {id:"remaining",name:"Remaining print time",hint:"Numeric remaining duration; select the source unit below"}
    ],
    slots:[
      {name:"Print progress",source:"progress",settings:{kind:"progress",label:"PRINT",color:"teal",decimals:0,minimum:0,maximum:100}},
      {name:"Printer status",source:"status",settings:{kind:"status",label:"STATUS",color:"white"}},
      {name:"Nozzle temperature",source:"nozzle",settings:{kind:"sensor",label:"NOZZLE",icon:"temperature",color:"amber"}},
      {name:"Bed temperature",source:"bed",settings:{kind:"sensor",label:"BED",icon:"temperature",color:"red"}},
      {name:"Remaining print time",source:"remaining",settings:{kind:"countdown",label:"TIME LEFT",color:"blue",countdown_source:"duration",countdown_target:"",countdown_unit:"seconds"}}
    ]
  }
];
function templateSourceValue(source,value){
  return validEntityId(value)&&(!source.domain||value.startsWith(source.domain+"."))?value:"";
}
function uniqueTemplateName(name,scenes){
  const names=new Set(scenes.map(s=>s.name.trim().toLowerCase()));
  if(!names.has(name.toLowerCase()))return name;
  for(let n=2;n<=scenes.length+2;n++){
    const suffix=" ("+n+")",candidate=name.slice(0,40-suffix.length)+suffix;
    if(!names.has(candidate.toLowerCase()))return candidate;
  }
}
function templateSceneDraft(template,scenes,setup){
  const sources=new Map(template.sources.map(source=>[source.id,templateSourceValue(source,setup.entities[source.id])]));
  const slots=Object.fromEntries(template.slots.map((spec,i)=>{
    const entity=spec.source?sources.get(spec.source):"";
    if(spec.source&&!entity&&setup.disableMissing)return [String(i+1),{...fresh(),empty_mode:"blank"}];
    const slot={...fresh(),...clone(spec.settings),entity_id:entity||""};
    if(slot.kind==="countdown"&&slot.countdown_source==="duration")slot.countdown_unit=setup.durationUnit;
    return [String(i+1),slot];
  }));
  return {id:null,name:uniqueTemplateName(template.name,scenes),slots};
}
const newTemplateSetup=(id=null)=>({id,entities:{},disableMissing:false,durationUnit:"seconds"});
const el = (tag, text, cls) => {const e=document.createElement(tag); if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
const pixel = (v, n) => [...String(v??"").normalize("NFC").trim()].map(c=>c==="µ"||c==="μ"?"µ":c==="ß"?c:c.toUpperCase()).join("").replace(/[^A-Z0-9 .,%/\+\-!?:°ÄÖÜßµ²³₂]/gu,"?").slice(0,n).trim();
// Calendar titles use one display cell for an ellipsis; other text is unchanged.
function calendarTitle(value) {
  const rendered=[...String(value??"").normalize("NFC").trim()].map(c=>c==="µ"||c==="μ"?"µ":c==="ß"?c:c.toUpperCase()).join("").replace(/[^A-Z0-9 .,%/\+\-!?:°ÄÖÜßµ²³₂…]/gu,"?").trim();
  return (rendered.length>10?rendered.slice(0,9).trimEnd()+"…":rendered)||"EVENT";
}
const finite = v => v!=="" && v!=null && Number.isFinite(Number(v));

// Firmware-derived geometry. Keep in sync with clock_renderer.h and widget_layout.h.
// tests/test_frontend_preview.cjs checks the tables directly against the C++ source.
const PIXEL_GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!-?.,%/+:°ÄÖÜßµ²³₂…";
const PIXEL_FONT = [[14,17,17,31,17,17,17],[30,17,17,30,17,17,30],[14,17,16,16,16,17,14],[30,17,17,17,17,17,30],[31,16,16,30,16,16,31],[31,16,16,30,16,16,16],[14,17,16,23,17,17,15],[17,17,17,31,17,17,17],[14,4,4,4,4,4,14],[7,2,2,2,2,18,12],[17,18,20,24,20,18,17],[16,16,16,16,16,16,31],[17,27,21,21,17,17,17],[17,25,21,19,17,17,17],[14,17,17,17,17,17,14],[30,17,17,30,16,16,16],[14,17,17,17,21,18,13],[30,17,17,30,20,18,17],[15,16,16,14,1,1,30],[31,4,4,4,4,4,4],[17,17,17,17,17,17,14],[17,17,17,17,17,10,4],[17,17,17,21,21,27,17],[17,17,10,4,10,17,17],[17,17,10,4,4,4,4],[31,1,2,4,8,16,31],[14,17,19,21,25,17,14],[4,12,4,4,4,4,14],[14,17,1,2,4,8,31],[30,1,1,14,1,1,30],[2,6,10,18,31,2,2],[31,16,16,30,1,1,30],[14,16,16,30,17,17,14],[31,1,2,4,8,8,8],[14,17,17,14,17,17,14],[14,17,17,15,1,1,14],[4,4,4,4,4,0,4],[0,0,0,31,0,0,0],[14,17,1,2,4,0,4],[0,0,0,0,0,6,6],[0,0,0,0,6,6,4],[17,2,4,8,17,0,0],[1,1,2,4,8,16,16],[0,4,4,31,4,4,0],[0,6,6,0,6,6,0],[14,10,14,0,0,0,0],[10,0,14,17,31,17,17],[10,0,14,17,17,17,14],[10,0,17,17,17,17,14],[12,18,18,28,18,18,28],[0,0,17,17,17,30,16],[14,2,4,8,14,0,0],[14,2,6,2,14,0,0],[0,0,14,2,4,8,14],[0,0,0,0,0,0,21]];
const WEATHER_CONDITIONS = {"sunny":[1,"SUNNY"],"clear-night":[2,"CLEAR"],"partlycloudy":[3,"PART CLOUD"],"cloudy":[4,"CLOUDY"],"rainy":[5,"RAIN"],"pouring":[6,"POURING"],"snowy":[7,"SNOW"],"snowy-rainy":[8,"SLEET"],"lightning":[9,"LIGHTNING"],"lightning-rainy":[10,"STORM"],"hail":[11,"HAIL"],"fog":[12,"FOG"],"windy":[13,"WINDY"],"windy-variant":[14,"WINDY"],"exceptional":[0,"WEATHER"]};
const WEATHER_ICONS = [[],[["circle",120,105,19,0],["line",120,81,120,73,0],["line",120,129,120,137,0],["line",96,105,88,105,0],["line",144,105,152,105,0],["line",103,88,97,82,0],["line",137,88,143,82,0],["line",103,122,97,128,0],["line",137,122,143,128,0]],[["circle",119,103,30,0],["circle",133,90,27,1]],[["circle",100,91,15,0],["line",100,71,100,63,0],["line",100,111,100,119,0],["line",80,91,72,91,0],["line",120,91,128,91,0],["line",86,77,80,71,0],["line",114,77,120,71,0],["line",86,105,80,111,0],["line",114,105,120,111,0],["circle",108,113,18,1],["circle",125,100,26,1],["circle",152,111,22,1],["rect",105,111,49,20,1],["circle",108,113,15,0],["circle",125,100,23,0],["circle",152,111,19,0],["rect",107,111,48,17,0]],[["circle",96,105,15,0],["circle",113,92,23,0],["circle",140,103,19,0],["rect",95,103,48,17,0]],[["circle",96,97,15,0],["circle",113,84,23,0],["circle",140,95,19,0],["rect",95,95,48,17,0],["line",91,120,85,132,0],["line",119,120,113,132,0],["line",147,120,141,132,0]],[["circle",96,97,15,0],["circle",113,84,23,0],["circle",140,95,19,0],["rect",95,95,48,17,0],["line",91,120,85,132,0],["line",110,120,104,132,0],["line",129,120,123,132,0],["line",148,120,142,132,0],["line",103,125,97,137,0],["line",139,125,133,137,0]],[["circle",96,97,15,0],["circle",113,84,23,0],["circle",140,95,19,0],["rect",95,95,48,17,0],["line",94,124,106,124,0],["line",100,118,100,130,0],["line",96,120,104,128,0],["line",96,128,104,120,0],["line",134,124,146,124,0],["line",140,118,140,130,0],["line",136,120,144,128,0],["line",136,128,144,120,0]],[["circle",96,97,15,0],["circle",113,84,23,0],["circle",140,95,19,0],["rect",95,95,48,17,0],["line",91,120,85,132,0],["line",134,124,146,124,0],["line",140,118,140,130,0],["line",136,120,144,128,0],["line",136,128,144,120,0]],[["circle",96,97,15,0],["circle",113,84,23,0],["circle",140,95,19,0],["rect",95,95,48,17,0],["line",124,113,111,125,0],["line",111,125,124,125,0],["line",124,125,115,137,0]],[["circle",96,97,15,0],["circle",113,84,23,0],["circle",140,95,19,0],["rect",95,95,48,17,0],["line",124,113,111,125,0],["line",111,125,124,125,0],["line",124,125,115,137,0],["line",91,120,85,132,0],["line",150,120,144,132,0]],[["circle",96,97,15,0],["circle",113,84,23,0],["circle",140,95,19,0],["rect",95,95,48,17,0],["circle",96,126,4,0],["circle",120,132,4,0],["circle",144,126,4,0]],[["circle",96,93,15,0],["circle",113,80,23,0],["circle",140,91,19,0],["rect",95,91,48,17,0],["line",80,115,160,115,0],["line",90,125,150,125,0],["line",100,135,140,135,0]],[["line",79,98,152,98,0],["line",152,98,159,91,0],["line",159,91,152,84,0],["line",93,110,164,110,0],["line",164,110,171,117,0],["line",171,117,164,124,0],["line",76,123,128,123,0]],[["circle",86,91,15,0],["circle",103,78,23,0],["circle",130,89,19,0],["rect",85,89,48,17,0],["line",80,113,160,113,0],["line",160,113,168,120,0],["line",168,120,160,127,0],["line",90,128,140,128,0]]];
const TEXT_BANDS = {"SPAN_VALUE":[150,202,7,160],"LARGE_VALUE":[57,149,13,194],"LARGE_UNIT":[158,193,5,158],"LARGE_VALUE_ONLY":[58,182,17,198],"WEATHER_LABEL":[35,59,3,155],"WEATHER_VALUE":[146,184,5,170],"WEATHER_UNIT":[191,210,3,135],"WIDGET_LABEL":[44,72,4,176],"WIDGET_VALUE":[78,148,9,176],"WIDGET_UNIT":[156,184,4,160],"WIDGET_VALUE_ONLY":[78,162,9,176],"GAUGE_LABEL":[65,86,4,144,90],"GAUGE_VALUE":[91,147,8,156,90],"GAUGE_UNIT":[155,183,4,144,90],"GAUGE_VALUE_ONLY":[91,161,9,156,90],"GRAPH_LABEL":[44,65,4,144],"GRAPH_VALUE":[70,119,7,164],"GRAPH_UNIT":[126,147,3,160],"GRAPH_VALUE_ONLY":[70,147,9,164],"EMPTY_VALUE":[106,134,4,176]};
const GAUGE_RING = [[50,190],[42,181],[35,171],[30,161],[25,149],[23,138],[21,126],[21,114],[23,102],[25,91],[30,79],[35,69],[42,59],[50,50],[59,42],[69,35],[79,30],[91,25],[102,23],[114,21],[126,21],[138,23],[149,25],[161,30],[171,35],[181,42],[190,50],[198,59],[205,69],[210,79],[215,91],[217,102],[219,114],[219,126],[217,138],[215,149],[210,161],[205,171],[198,181],[190,190]];

const idiv = (a,b) => Math.trunc(a/b);
const roundEven = n => {const a=Math.floor(n),f=n-a;return f===.5?(a%2===0?a:a+1):Math.round(n);};
function fixedEven(n,p) {
  // Python's fixed formatting rounds exact binary ties to even. JS toFixed
  // otherwise uses the same correctly rounded decimal representation.
  const a=Math.abs(n);
  if(a<1e15 && (a*2**p)%1===.5) {
    const digits=String(roundEven(a*10**p)).padStart(p+1,"0");
    return (n<0||Object.is(n,-0)?"-":"")+(p?digits.slice(0,-p)+"."+digits.slice(-p):digits);
  }
  return (Object.is(n,-0)?"-":"")+n.toFixed(p);
}
function displayNumber(raw) {
  const s=String(raw??"").trim();
  // HA state strings are decimal numbers, not JS hexadecimal or empty strings.
  if(!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(s.replace(/(?<=\d)_(?=\d)/g,"")))return null;
  const n=Number(s.replaceAll("_",""));
  return Number.isFinite(n)?n:null;
}
function valueText(value, decimals) {
  const n=displayNumber(value);
  if(n===null)return pixel(value,8)||"--";
  const places=Math.max(0,Math.min(4,Math.trunc(Number(decimals)||0)));
  for(let p=places;p>=0;p--){const v=fixedEven(n,p);if(!/[eE]/.test(v)&&v.length<=8)return v;}
  for(let p=2;p>=0;p--){
    const v=n.toExponential(p).toUpperCase().replace(/E([+-])(\d+)$/,(_,sign,digits)=>"E"+sign+digits.padStart(2,"0"));
    if(v.length<=8)return v;
  }
  return "--";
}
// Keep option order and compact transport codes in sync with text_format.py
// and the firmware's fit_wrapped_text / marquee_step_ms.
const TEXT_ALIGNMENTS=[["center","Center"],["left","Left"],["right","Right"]];
const TEXT_SIZES=[["auto","Auto (largest fit)"],["medium","Medium"],["small","Small"]];
const TEXT_LINES=[["1","Single line"],["2","Up to 2 lines"],["3","Up to 3 lines"],["4","Up to 4 lines"]];
const MARQUEE_MODES=[["auto","Automatic (long text)"],["always","Always scroll"],["off","Off (first five glyphs)"]];
const MARQUEE_SPEEDS=[["slow","Slow · 1 glyph/s"],["normal","Normal · 2 glyphs/s"],["fast","Fast · 4 glyphs/s"]];
const MARQUEE_MS={slow:1000,normal:500,fast:250};
const TEXT_KEYS={text:["text_alignment","text_size","text_max_lines"],span_text:["text_alignment","marquee_mode","marquee_speed"]};
const hasTextFormat=s=>(TEXT_KEYS[s.kind]||[]).some(k=>Object.hasOwn(s,k));
function textLayoutProgress(s){
  const align=TEXT_ALIGNMENTS.findIndex(([v])=>v===(s.text_alignment||"center"));
  const size=TEXT_SIZES.findIndex(([v])=>v===(s.text_size||"auto"));
  const lines=Number(s.text_max_lines||"4");
  return align===0&&size===0&&lines===4?-1:align*12+size*4+lines-1;
}
const scrollText=(s,text)=>!!text&&(s.marquee_mode||"auto")!=="off"&&(text.length>5||s.marquee_mode==="always");
function multiOrbChars(value,numeric=false,decimals=0,alignment="center"){
  if(numeric){
    const n=displayNumber(value);if(n===null)return null;
    let text="OVFL";
    for(let p=Math.max(0,Math.min(4,Math.trunc(Number(decimals)||0)));p>=0;p--){
      const v=fixedEven(n,p);if(!/[eE]/.test(v)&&v.length<=5){text=v;break;}
    }
    return text.padStart(5," ");
  }
  const text=pixel(value,5);if(!text)return null;
  const left=alignment==="left"?0:alignment==="right"?5-text.length:Math.floor((5-text.length)/2);
  return " ".repeat(left)+text+" ".repeat(5-left-text.length);
}
function marqueeWindow(text,step){
  const padded=text+(text.length===1?"    ":"   ");
  return Array.from({length:5},(_,i)=>padded[(step+i)%padded.length]).join("");
}
function multiOrbDisplay(s,state,slotIndex,step=0){
  const raw=s.entity_id?state?.state:s.label;
  const numeric=s.kind==="span_value";
  let chars=raw==null||(s.entity_id&&["unknown","unavailable"].includes(raw))?null:multiOrbChars(raw,numeric,s.decimals,s.text_alignment);
  if(chars!==null&&!numeric){const text=pixel(raw,32);if(scrollText(s,text))chars=marqueeWindow(text,step);}
  if(chars===null)return slotIndex===3?{empty:"NO DATA"}:{blank:true};
  const char=chars[slotIndex-1];
  if(char===" ")return {blank:true};
  let color=s.color;
  if(numeric){
    const n=displayNumber(raw);
    for(const rule of [...(s.threshold_rules||[])].sort((a,b)=>a.threshold-b.threshold))if(n>=Number(rule.threshold))color=rule.color;
  }
  return {value:char,unit:"",color:colorHex(color)};
}
function percentValue(n,min,max) {
  if(!Number.isFinite(n)||!Number.isFinite(min)||!Number.isFinite(max)||max<=min)return 0;
  if(n<=min)return 0;
  if(n>=max)return 100;
  return roundEven(100*((n-min)/(max-min)));
}
function dateDisplay(slot, timezone, haLanguage, now=new Date()) {
  if(!timezone)return {empty:"NO DATA"};
  try {
    const parts=Object.fromEntries(new Intl.DateTimeFormat("en-GB",{timeZone:timezone,weekday:"long",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(now).map(p=>[p.type,p.value]));
    const language=slot.date_language==="auto"||!slot.date_language?String(haLanguage||"en").toLowerCase().split(/[-_]/)[0]:slot.date_language;
    if(slot.date_view==="month"){
      const y=Number(parts.year),m=Number(parts.month),d=Number(parts.day);
      const first=(new Date(Date.UTC(y,m-1,1)).getUTCDay()+6)%7,days=new Date(Date.UTC(y,m,0)).getUTCDate();
      const thursday=new Date(Date.UTC(y,m-1,d));thursday.setUTCDate(d+3-(thursday.getUTCDay()+6)%7);
      const week=Math.floor((thursday-new Date(Date.UTC(thursday.getUTCFullYear(),0,1)))/604800000)+1;
      const months=Object.hasOwn(DATE_MONTHS,language)?DATE_MONTHS[language]:DATE_MONTHS.en;
      return {label:months[m-1]+" "+parts.year,value:parts.day+"/"+days,unit:(Object.hasOwn(DATE_WEEK_PREFIXES,language)?DATE_WEEK_PREFIXES[language]:"W")+" "+String(week).padStart(2,"0"),progress:first,color:colorHex(slot.color||"teal")};
    }
    return {label:(Object.hasOwn(DATE_WEEKDAYS,language)?DATE_WEEKDAYS[language]:DATE_WEEKDAYS.en)[DATE_WEEKDAYS.en.indexOf(parts.weekday.toUpperCase())],value:parts.day+"."+parts.month+".",unit:parts.year.padStart(4,"0"),color:colorHex(slot.color||"teal")};
  }catch{return {empty:"NO DATA"};}
}
function calendarDisplay(slot,state,timezone) {
  if(!state||["unknown","unavailable"].includes(state.state)||!timezone)return {empty:"NO DATA"};
  const a=state.attributes||{}, raw=a.start_time;
  if(typeof raw!=="string"||!raw)return {empty:"NO DATA"};
  const match=raw.match(/^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$/);
  if(!match)return {empty:"NO DATA"};
  let [,year,month,day,hour,minute,offset]=match;
  const allDay=a.all_day===true||!hour;
  try {
    const check=new Date(year+"-"+month+"-"+day+"T00:00:00Z");
    if(!Number.isFinite(check.getTime())||check.toISOString().slice(0,10)!==year+"-"+month+"-"+day||(hour&&(Number(hour)>23||Number(minute)>59)))return {empty:"NO DATA"};
    // All-day dates are floating local calendar dates, never shifted.
    if(!allDay&&offset){
      const parts=Object.fromEntries(new Intl.DateTimeFormat("en-GB",{timeZone:timezone,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(new Date(raw.replace(" ","T"))).map(p=>[p.type,p.value]));
      ({year,month,day,hour,minute}=parts);
    }
    const label=calendarTitle(String(slot.label||"").trim()||a.message||"EVENT");
    return {label,value:allDay?"ALL DAY":hour+":"+minute,unit:day+"."+month+".",color:colorHex(slot.color||"teal")};
  }catch{return {empty:"NO DATA"};}
}

const COUNTDOWN_SOURCES=[["timer","Home Assistant timer"],["timestamp","Timestamp entity"],["target","Fixed target date/time"],["duration","Remaining duration entity"]];
const COUNTDOWN_UNITS=[["seconds","Seconds"],["minutes","Minutes"],["hours","Hours"],["days","Days"]];
const COUNTDOWN_FACTORS={seconds:1,minutes:60,hours:3600,days:86400};
function countdownTarget(raw,zone){
  if(typeof raw!=="string")return null;
  const m=raw.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?(Z|[+-]\d{2}:\d{2})?$/);
  if(!m)return null;
  const [y,mo,d,h,mi,se]=m.slice(1,7).map(v=>Number(v||0));
  const ms=Number("0."+(m[7]||"0"))*1000;
  if(!y||mo<1||mo>12||d<1||d>31||h>23||mi>59||se>59)return null;
  const utc=(year,month,day,hour,minute,second)=>{
    const date=new Date(0);date.setUTCFullYear(year,month-1,day);date.setUTCHours(hour,minute,second,0);return date;
  };
  const date=utc(y,mo,d,h,mi,se);
  if(date.getUTCFullYear()!==y||date.getUTCMonth()!==mo-1||date.getUTCDate()!==d)return null;
  const base=date.getTime(),offset=m[8];
  if(offset==="Z")return (base+ms)/1000;
  if(offset){
    const oh=Number(offset.slice(1,3)),om=Number(offset.slice(4,6));
    if(oh>23||om>59)return null;
    return (base+ms-(offset[0]==="+"?1:-1)*(oh*60+om)*60000)/1000;
  }
  try{
    const fmt=new Intl.DateTimeFormat("en-GB",{timeZone:zone||"UTC",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"});
    const local=instant=>{
      const p=Object.fromEntries(fmt.formatToParts(new Date(instant)).map(x=>[x.type,x.value]));
      return utc(+p.year,+p.month,+p.day,+p.hour,+p.minute,+p.second).getTime();
    };
    const candidates=new Set();
    for(const delta of [-86400000,0,86400000]){
      const sample=base+delta,candidate=base-(local(sample)-sample);
      if(local(candidate)===base)candidates.add(candidate);
    }
    return candidates.size===1?([...candidates][0]+ms)/1000:null;
  }catch{return null;}
}
// HA date/time selectors edit wall-clock components, not JS Date instants.
function countdownPickerParts(raw){
  if(!raw)return {date:"",time:"00:00:00",fraction:"",offset:""};
  const m=typeof raw==="string"&&raw.match(/^(\d{4}-\d{2}-\d{2})?[T ](?:(\d{2}:\d{2})(?::(\d{2})(\.\d{1,6})?)?)?(Z|[+-]\d{2}:\d{2})?$/);
  if(!m)return null;
  const parts={date:m[1]||"",time:m[2]?m[2]+":"+(m[3]||"00"):"",fraction:m[4]||"",offset:m[5]||""};
  // Validate components independently of HA's DST rules; a local fold still
  // needs an explicit offset to save, but can be edited with the picker.
  if(countdownTarget((parts.date||"2000-01-01")+"T"+(parts.time||"00:00:00")+parts.fraction+(parts.offset||"Z"),"UTC")===null)return null;
  return parts;
}
function countdownPickerValue(parts){
  return parts.date+"T"+parts.time+parts.fraction+parts.offset;
}
function countdownRemaining(raw){
  const m=typeof raw==="string"&&raw.match(/^(?:(\d{1,6}) days?, )?(\d{1,8}):([0-5]\d):([0-5]\d)(?:\.(\d{1,6}))?$/);
  return m?Number(m[1]||0)*86400+Number(m[2])*3600+Number(m[3])*60+Number(m[4])+Number("0."+(m[5]||"0")):null;
}
function countdownFormat(seconds){
  if(seconds===null||!Number.isFinite(seconds)||seconds<0||seconds>999999*86400)return null;
  if(seconds===0)return "DONE";
  const n=Math.ceil(seconds);
  if(n<86400)return [Math.floor(n/3600),Math.floor(n/60)%60,n%60].map(x=>String(x).padStart(2,"0")).join(":");
  const hours=Math.ceil(seconds/3600);
  return hours>=24000?Math.ceil(seconds/86400)+"D":Math.floor(hours/24)+"D "+hours%24+"H";
}
function countdownDisplay(s,state,zone,instant=new Date()){
  const mode=s.countdown_source||"timer",raw=state?.state,a=state?.attributes||{};
  const label=pixel(s.label||a.friendly_name||s.entity_id||"COUNTDOWN",10)||"COUNTDOWN",color=colorHex(s.color);
  const target=raw=>{const t=countdownTarget(raw,zone);return t===null?null:Math.max(0,t-instant.getTime()/1000);};
  let remaining=null,unit="";
  if(mode==="target")remaining=target(s.countdown_target);
  else if(typeof raw!=="string"||["unknown","unavailable"].includes(raw))return {empty:"NO DATA"};
  else if(mode==="timer"){
    if(raw==="idle")return {label,value:"IDLE",unit:"",color};
    if(raw==="paused"){remaining=countdownRemaining(a.remaining);unit="PAUSED";}
    else if(raw==="active")remaining=target(a.finishes_at);
  }else if(mode==="timestamp")remaining=target(raw);
  else if(mode==="duration"&&/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(raw.trim())&&Object.hasOwn(COUNTDOWN_FACTORS,s.countdown_unit||"seconds"))remaining=Number(raw)*COUNTDOWN_FACTORS[s.countdown_unit||"seconds"];
  const value=countdownFormat(remaining);
  return value===null?{empty:"NO DATA"}:{label,value,unit,color};
}

function singleOrbText(value){
  const rendered=[...String(value??"").replace(/\s+/gu," ").normalize("NFC").trim()].map(c=>c==="µ"||c==="μ"?"µ":c==="ß"?c:c.toUpperCase()).join("").replace(/[^A-Z0-9 .,%/\+\-!?:°ÄÖÜßµ²³₂…]/gu,"?").trim();
  return rendered.length>32?rendered.slice(0,31).trimEnd()+"…":rendered;
}
function display(slot, state, mdiMask=null) {
  if(slot.kind==="text"){
    const raw=slot.entity_id?state?.state:slot.label;
    const value=raw==null||(slot.entity_id&&["unknown","unavailable"].includes(raw))?"":singleOrbText(raw);
    const format=textLayoutProgress(slot);
    return value?{value,color:colorHex(slot.color),...(format!==-1?{format}:{})}:{empty:"NO DATA"};
  }
  if(slot.kind==="disabled"){
    const mode=slot.empty_mode||"no_data";
    return {empty:mode==="custom"?pixel(slot.empty_text,8)||"NO DATA":EMPTY_LABELS[mode]??"NO DATA",blank:mode==="blank"};
  }
  if(!validEntityId(slot.entity_id)||!state)return {empty:"NO DATA"};
  const raw=state.state, rawValue=slot.kind==="weather"?state.attributes?.temperature:raw, number=displayNumber(rawValue);
  const [condition,conditionLabel]=Object.hasOwn(WEATHER_CONDITIONS,raw)?WEATHER_CONDITIONS[raw]:[0,"WEATHER"];
  const label=pixel(slot.label||(slot.kind==="weather"?((Object.hasOwn(FORECAST_LABELS,slot.weather_period)?FORECAST_LABELS[slot.weather_period]:conditionLabel)):state.attributes?.friendly_name||slot.entity_id),10)||"SENSOR";
  let color=slot.color;
  // A fresh draft with unavailable input has never dispatched a value.
  // Hardware can retain a previous value until TTL expires; the draft does not.
  if(raw==null||raw==="unknown"||raw==="unavailable"||(["gauge","progress","graph","weather","span_progress","span_graph"].includes(slot.kind)&&number===null))
    return {empty:"NO DATA"};
  let val=valueText(rawValue,slot.decimals);
  if(slot.kind==="status") {
    const fold=s=>String(s).toLowerCase().replaceAll("ß","ss").replaceAll("ς","σ");
    const rule=(slot.status_rules||[]).find(r=>fold(String(r.state).trim())===fold(raw));
    if(rule){color=rule.color;const text=String(rule.text||"").trim();if(text)val=pixel(text,8)||"--";}
  } else if(number!==null) {
    for(const rule of [...(slot.threshold_rules||[])].sort((a,b)=>a.threshold-b.threshold))if(number>=Number(rule.threshold))color=rule.color;
  }
  return {label,value:val,unit:pixel(slot.unit||(slot.kind==="weather"?state.attributes?.temperature_unit:state.attributes?.unit_of_measurement)||"",7),color:colorHex(color),...(slot.kind==="weather"?{condition}:{}),...(mdiSlot(slot)&&validMdiMask(mdiMask)?{mdiMask}:slot.kind==="sensor"&&slot.icon&&slot.icon!=="none"?{icon:WIDGET_ICON_CHOICES.findIndex(([id])=>id===slot.icon)}:{}),
    percent:percentValue(number,Number(slot.minimum),Number(slot.maximum)),number};
}
function fitWidgetText(length,band) {
  if(length<=0||length>10)return null;
  const [top,bottom,maxStep,maxWidth,radius=105]=band;
  const limit=Math.min(maxStep,idiv(bottom-top,7),idiv(maxWidth,6*length-1));
  const inside=(x,y)=>(x-120)**2+(y-120)**2<=radius**2;
  for(let step=limit;step>0;--step){
    const width=(6*length-1)*step,x=idiv(240-width,2),y=top+idiv(bottom-top-7*step,2);
    const dot=Math.max(1,step-1),right=x+(6*length-2)*step+dot-1,last=y+6*step+dot-1;
    if(inside(x,y)&&inside(right,y)&&inside(x,last)&&inside(right,last))return {x,y,step,dot};
  }
  return null;
}
// Match firmware fit_wrapped_text exactly, including integer geometry.
function fitWrappedText(text,format=-1){
  if(text.length<1||text.length>32||!Number.isInteger(format)||format < -1||format>35)return null;
  const alignment=format<0?0:idiv(format,12),size=format<0?0:idiv(format,4)%3;
  const maxStep=size===1?6:size===2?4:26,maxLines=format<0?4:format%4+1;
  const inside=(x,y)=>(x-120)**2+(y-120)**2<=105**2;
  for(let step=maxStep;step>=1;--step){
    for(let cols=Math.min(text.length,idiv(idiv(210,step)+1,6));cols>=1;--cols){
      const lines=[],dot=Math.max(1,step-1);
      let pos=0;
      while(pos<text.length&&lines.length<maxLines){
        while(pos<text.length&&text[pos]===" ")pos++;
        if(pos===text.length)break;
        let end=Math.min(pos+cols,text.length);
        if(end<text.length&&text[end]!==" "){
          let split=end;
          while(split>pos&&text[split-1]!==" ")split--;
          if(split>pos)end=split;
          else{
            let wordEnd=end,wordStart=pos;
            while(wordEnd<text.length&&text[wordEnd]!==" ")wordEnd++;
            while(wordStart>0&&text[wordStart-1]!==" ")wordStart--;
            if(wordEnd-wordStart<=10)break;
          }
        }
        let visible=end;
        while(visible>pos&&text[visible-1]===" ")visible--;
        if(visible>pos)lines.push({offset:pos,length:visible-pos});
        pos=end;
      }
      while(pos<text.length&&text[pos]===" ")pos++;
      if(pos!==text.length||!lines.length)continue;
      const height=(9*lines.length-2)*step;
      if(height>210)continue;
      const top=idiv(240-height,2);
      let blockX=15;
      if(alignment){
        const last=top+(9*lines.length-3)*step+dot-1;
        while(blockX<120&&(!inside(blockX,top)||!inside(blockX,last)))blockX++;
      }
      let fits=true;
      lines.forEach((line,i)=>{
        line.x=alignment===1?blockX:alignment===2?240-blockX-(6*line.length-2)*step-dot+1:idiv(240-(6*line.length-1)*step,2);
        line.y=top+9*i*step;
        const right=line.x+(6*line.length-2)*step+dot-1,bottom=line.y+6*step+dot-1;
        if(!inside(line.x,line.y)||!inside(right,line.y)||!inside(line.x,bottom)||!inside(right,bottom))fits=false;
      });
      if(fits)return {step,dot,lines};
    }
  }
  return null;
}
function drawWrappedText(painter,text,color,format=-1){
  const layout=fitWrappedText(text,format);
  if(!layout)return;
  for(const line of layout.lines){
    for(let i=0;i<line.length;i++){
      const glyph=PIXEL_FONT[PIXEL_GLYPHS.indexOf(text[line.offset+i])];
      if(!glyph)continue;
      for(let row=0;row<7;row++)for(let col=0;col<5;col++)
        if(glyph[row]&(16>>col))painter.rect(line.x+(i*6+col)*layout.step,line.y+row*layout.step,layout.dot,layout.dot,color);
    }
  }
}
function analogDisplay(slot,localZone,instant=new Date()){
  try{
    const zone=slot.clock_timezone==="local"||!slot.clock_timezone?localZone||"UTC":slot.clock_timezone;
    const parts=Object.fromEntries(new Intl.DateTimeFormat("en-GB",{timeZone:zone,hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"}).formatToParts(instant).map(p=>[p.type,p.value]));
    const seconds=slot.clock_seconds!==false;
    return {color:slot.color,label:pixel(slot.label,10),time:Number(parts.hour)*3600+Number(parts.minute)*60+(seconds?Number(parts.second):0),seconds};
  }catch{return {color:slot.color,label:"",time:-1,seconds:false};}
}
const ANALOG_SIN_QUARTER=Array.from({length:91},(_,i)=>Math.round(Math.sin(i*Math.PI/180)*1024));
function analogSin(half){
  let angle=((half%720)+720)%720;const negative=angle>=360;if(negative)angle-=360;if(angle>180)angle=360-angle;
  const i=idiv(angle,2);let value=ANALOG_SIN_QUARTER[i];if(angle%2)value=idiv(value+ANALOG_SIN_QUARTER[i+1]+1,2);
  return negative?-value:value;
}
function analogPoint(angle,radius){
  const scale=v=>idiv(v*radius+(v<0?-512:512),1024);
  return [120+scale(analogSin(angle)),120-scale(analogSin(angle+180))];
}
function drawAnalogRaster(p,v,brightness){
  const lit=rgb565Color(v.color,brightness),muted=rgb565Color(v.color,idiv(brightness,3)),accent=rgb565Color("#FF5252",brightness);
  const wire=(a,b,r,c)=>{const dx=b[0]-a[0],dy=b[1]-a[1],steps=Math.max(Math.abs(dx),Math.abs(dy));
    if(steps)for(let i=0;i<=steps;i+=Math.max(1,r))p.circle(a[0]+idiv(dx*i,steps),a[1]+idiv(dy*i,steps),r,c,true);
    p.circle(b[0],b[1],r,c,true);};
  for(let tick=0;tick<60;tick++){
    const major=tick%5===0,a=analogPoint(tick*12,major?92:100),b=analogPoint(tick*12,105);
    if(major)wire(a,b,1,lit);else p.line(...a,...b,muted);
  }
  for(const [ch,x,y] of [["1",103,31],["2",121,31],["3",190,110],["6",113,190],["9",36,110]]){
    const glyph=PIXEL_FONT[PIXEL_GLYPHS.indexOf(ch)];
    for(let row=0;row<7;row++)for(let col=0;col<5;col++)if(glyph[row]&(16>>col))p.rect(x+col*3,y+row*3,2,2,lit);
  }
  if(v.time<0||!Number.isFinite(v.time)){drawPixelText(p,"NO TIME",[102,138,4,175],lit);return;}
  if(v.label&&v.label!=="-")drawPixelText(p,v.label,[151,183,2,160],lit);
  wire([120,120],analogPoint(idiv(v.time,60)%720,54),4,lit);
  wire([120,120],analogPoint(idiv(v.time,5)%720,80),2,lit);
  if(v.seconds){const second=(v.time%60)*12;p.line(...analogPoint(second+360,18),...analogPoint(second,95),accent);}
  p.circle(120,120,5,v.seconds?accent:lit,true);
}
function rgb565Color(value,brightness=100) {
  const [r,g,b]=colorArray(value).map(v=>idiv(v*brightness,100));
  const R=r>>3,G=g>>2,B=b>>3;
  // Expand the actual 5/6/5 channel values for the browser display.
  return rgbHex([(R<<3)|(R>>2),(G<<2)|(G>>4),(B<<3)|(B>>2)]);
}
function drawPixelText(painter,text,band,color) {
  const pos=fitWidgetText(text.length,band);
  if(!pos)return;
  for(let i=0;i<text.length;i++){
    const glyph=PIXEL_FONT[PIXEL_GLYPHS.indexOf(text[i])];
    if(!glyph)continue;
    for(let row=0;row<7;row++)for(let col=0;col<5;col++)
      if(glyph[row]&(16>>col))painter.rect(pos.x+(i*6+col)*pos.step,pos.y+row*pos.step,pos.dot,pos.dot,color);
  }
}
// Integer circle and Bresenham line rasterization match ESPHome Display
// primitives (esphome/components/display/display.cpp, version 2026.11.0).
function pixelPainter(ctx) {
  function rect(x,y,w,h,c){ctx.fillStyle=c;ctx.fillRect(x,y,w,h);}
  const dot=(x,y,c)=>rect(x,y,1,1,c);
  function circle(cx,cy,r,c,filled=false) {
    let dx=-r,dy=0,err=2-2*r;
    do{
      dot(cx-dx,cy+dy,c);dot(cx+dx,cy+dy,c);dot(cx+dx,cy-dy,c);dot(cx-dx,cy-dy,c);
      if(filled){rect(cx+dx,cy+dy,-2*dx+1,1,c);rect(cx+dx,cy-dy,-2*dx+1,1,c);}
      let e2=err;
      if(e2<dy){err+=++dy*2+1;if(-dx===dy&&e2<=dx)e2=0;}
      if(e2>dx)err+=++dx*2+1;
    }while(dx<=0);
  }
  function line(x1,y1,x2,y2,c) {
    const dx=Math.abs(x2-x1),sx=x1<x2?1:-1,dy=-Math.abs(y2-y1),sy=y1<y2?1:-1;
    let err=dx+dy;
    while(true){
      dot(x1,y1,c);if(x1===x2&&y1===y2)break;
      const e2=2*err;if(e2>=dy){err+=dy;x1+=sx;}if(e2<=dx){err+=dx;y1+=sy;}
    }
  }
  return {rect,circle,line};
}
function normalizedPreviewHistory(samples,slot) {
  if(samples.length<2)return [];
  let lo=Number(slot.minimum),hi=Number(slot.maximum);
  if(slot.graph_auto_scale){
    lo=Math.min(...samples);hi=Math.max(...samples);
    if(hi===lo)return samples.map(()=>50);
    if(Number.isFinite(hi-lo))return samples.map(v=>5+roundEven(90*((v-lo)/(hi-lo))));
    lo=Number(slot.minimum);hi=Number(slot.maximum);
  }
  return samples.map(v=>percentValue(v,lo,hi));
}
function splitSpanGraph(samples){
  if(samples.length<2)return [];
  const last=samples.length-1,points=Array.from({length:31},(_,i)=>{
    const left=idiv(i*last,30),fraction=(i*last)%30,right=Math.min(left+1,last);
    return idiv(samples[left]*(30-fraction)+samples[right]*fraction+15,30);
  });
  return Array.from({length:5},(_,i)=>points.slice(i*6,i*6+7));
}
// Draw an unscaled logical 240x240 display. CSS clips it to the round panel.
const MONTH_DIGITS=[[7,5,5,5,7],[2,6,2,2,7],[7,1,7,4,7],[7,1,7,1,7],[5,5,7,1,1],[7,4,7,1,7],[7,4,7,5,7],[7,1,2,2,2],[7,5,7,5,7],[7,5,7,1,7]];
function monthCell(weekday,day){const pos=weekday+day-1;return [54+pos%7*22,77+idiv(pos,7)*20];}
function spanSegment(total,slot){return Math.max(0,Math.min(100,total*5-(slot-1)*100));}
function drawWidgetRaster(ctx,v,kind,normalizedSamples=[],brightness=100,slotIndex=1) {
  const p=pixelPainter(ctx),color=c=>rgb565Color(c,brightness);
  const muted=color("#82919b"),accent=color(v.color),white=color("#f0f0f0"),track=color("#1e282f");
  p.rect(0,0,240,240,"#000000");
  if(v.blank)return;
  p.circle(120,120,112,color("#18232a"));
  const text=(s,band,c)=>drawPixelText(p,s||"",TEXT_BANDS[band],c);
  if(v.empty){text(v.empty,"EMPTY_VALUE",muted);return;}
  if(v.stale){text(v.label,"WIDGET_LABEL",accent);text("--","WIDGET_VALUE",muted);text("STALE","WIDGET_UNIT",muted);return;}
  if(kind==="graph"&&normalizedSamples.length<2)kind="sensor";
  if(kind==="month"){
    drawPixelText(p,v.label,[25,52,3,154],accent);
    const weekdays=v.unit.startsWith("K")?"MODIMIDOFRSASO":"MOTUWETHFRSASU";
    const glyph=(ch,x,y,step,dot,c)=>{
      const rows=PIXEL_FONT[PIXEL_GLYPHS.indexOf(ch)];if(!rows)return;
      for(let r=0;r<7;r++)for(let col=0;col<5;col++)if(rows[r]&(16>>col))p.rect(x+col*step,y+r*step,dot,dot,c);
    };
    for(let i=0;i<7;i++){const x=54+i*22,c=i>=5?accent:muted;glyph(weekdays[i*2],x-5,56,1,1,c);glyph(weekdays[i*2+1],x+1,56,1,1,c);}
    p.line(43,69,197,69,muted);
    const [current,days]=v.value.split("/").map(Number);
    for(let day=1;day<=days;day++){
      const [x,y]=monthCell(v.progress,day),active=day===current;
      if(active)p.rect(x-9,y-1,18,17,accent);
      const c=active?"#000000":white;
      const digit=(n,left)=>{
        for(let r=0;r<5;r++)for(let col=0;col<3;col++)if(MONTH_DIGITS[n][r]&(4>>col))p.rect(left+col*2,y+r*3,2,3,c);
      };
      if(day>=10)digit(idiv(day,10),x-7);
      digit(day%10,day>=10?x+1:x-3);
    }
    drawPixelText(p,v.unit,[199,214,2,100],muted);return;
  }
  if(kind==="agenda"){
    const value=v.value||"";
    if(value.length!==32)return;
    const stamp=i=>value.slice(i,i+5).trimEnd(),title=i=>value.slice(i+5,i+15).trimEnd();
    drawPixelText(p,v.label,[24,49,3,146],accent);
    drawPixelText(p,stamp(0),[54,88,4,162],white);
    drawPixelText(p,title(0),[90,117,3,182],muted);
    if(stamp(15)){p.line(33,122,207,122,muted);drawPixelText(p,stamp(15),[130,158,4,162],white);drawPixelText(p,title(15),[159,188,3,160],muted);}
    const extra=Number(value.slice(30));if(extra)drawPixelText(p,"+"+extra+(extra===99?"+":""),[195,213,2,90],accent);return;
  }
  if(kind==="analog"){drawAnalogRaster(p,v,brightness);return;}
  if(kind==="text"){drawWrappedText(p,v.value||"",accent,v.format??-1);return;}
  const hasUnit=!!v.unit;
  if(kind==="span_progress"){
    p.rect(10,100,220,40,track);
    const width=idiv(220*spanSegment(v.percent,slotIndex),100);
    if(width>0)p.rect(10,100,width,40,accent);
    if(slotIndex===3){text(v.label,"WIDGET_LABEL",muted);text(v.percent+"%","SPAN_VALUE",accent);}
    return;
  }
  if(kind==="large"){
    text(v.value,hasUnit?"LARGE_VALUE":"LARGE_VALUE_ONLY",accent);
    text(v.unit,"LARGE_UNIT",muted);return;
  }
  if(kind==="sensor"&&(validMdiMask(v.mdiMask)||(v.icon>0&&v.icon<=WIDGET_ICONS.length))){
    text(v.label,"WEATHER_LABEL",accent);
    if(validMdiMask(v.mdiMask)){
      // Match the exact 24×24 MSB-first raster and horizontal runs in firmware.
      for(let y=0;y<24;y++){
        const lit=x=>v.mdiMask[y*3+Math.floor(x/8)]&(0x80>>(x%8));
        for(let x=0;x<24;){
          if(!lit(x)){x++;continue;}
          const start=x++;while(x<24&&lit(x))x++;
          p.rect(84+3*start,68+3*y,3*(x-start),3,accent);
        }
      }
    }else{
      const rows=WIDGET_ICONS[v.icon-1];
      for(let y=0;y<16;y++)for(let x=0;x<16;x++)if(rows[y]&(0x8000>>x))p.rect(88+4*x,72+4*y,4,4,accent);
    }
    text(v.value,"WEATHER_VALUE",white);text(v.unit,"WEATHER_UNIT",muted);return;
  }
  if(kind==="weather") {
    text(v.label,"WEATHER_LABEL",accent);
    const commands=WEATHER_ICONS[v.condition]||[];
    if(!commands.length)drawPixelText(p,"?",[70,138,8,90],accent);
    for(const [type,...args] of commands){const fill=args.pop()?"#000000":accent;if(type==="circle")p.circle(...args,fill,true);else p[type](...args,fill);}
    text(v.value,"WEATHER_VALUE",white);text(v.unit,"WEATHER_UNIT",muted);return;
  }
  if(kind==="gauge") {
    const active=idiv(v.percent*40+50,100);
    GAUGE_RING.forEach(([x,y],i)=>p.circle(x,y,4,i<active?accent:track,true));
    text(v.label,"GAUGE_LABEL",accent);
    text(v.value,hasUnit?"GAUGE_VALUE":"GAUGE_VALUE_ONLY",white);
    text(v.unit,"GAUGE_UNIT",muted);
    return;
  }
  if(kind==="span_graph"){
    const segment=splitSpanGraph(normalizedSamples)[slotIndex-1];
    if(!segment){if(slotIndex===3){text(v.label,"WIDGET_LABEL",accent);text(v.value,hasUnit?"WIDGET_VALUE":"WIDGET_VALUE_ONLY",white);text(v.unit,"WIDGET_UNIT",muted);}else p.rect(0,0,240,240,"#000000");return;}
    p.line(18,158,222,158,track);
    for(let i=1;i<segment.length;i++){
      const x0=18+idiv(204*(i-1),segment.length-1),x1=18+idiv(204*i,segment.length-1);
      const y0=156-idiv(82*segment[i-1],100),y1=156-idiv(82*segment[i],100);
      p.line(x0,y0,x1,y1,accent);p.line(x0,y0+1,x1,y1+1,accent);
    }
    if(slotIndex===3){text(v.label,"WEATHER_LABEL",muted);drawPixelText(p,v.value||"",[164,192,4,160],white);text(v.unit,"WEATHER_UNIT",muted);}
    return;
  }
  if(kind==="graph"){
    text(v.label,"GRAPH_LABEL",accent);
    text(v.value,hasUnit?"GRAPH_VALUE":"GRAPH_VALUE_ONLY",white);
    text(v.unit,"GRAPH_UNIT",muted);
    p.line(55,192,185,192,track);p.line(55,154,55,192,track);
    for(let i=1;i<normalizedSamples.length;i++){
      const n=normalizedSamples.length-1;
      const x0=55+idiv(130*(i-1),n),x1=55+idiv(130*i,n);
      const y0=191-idiv(37*normalizedSamples[i-1],100),y1=191-idiv(37*normalizedSamples[i],100);
      p.line(x0,y0,x1,y1,accent);p.line(x0,y0+1,x1,y1+1,accent);
    }
    return;
  }
  text(v.label,"WIDGET_LABEL",accent);
  text(v.value,hasUnit?"WIDGET_VALUE":"WIDGET_VALUE_ONLY",kind==="status"?accent:white);
  text(v.unit,"WIDGET_UNIT",muted);
  if(kind==="status")p.circle(120,196,8,accent,true);
  else if(kind==="progress"){
    p.rect(55,190,130,12,track);
    const width=idiv(130*v.percent,100);if(width>0)p.rect(55,190,width,12,accent);
  }
}
function draw(canvas,slot,state,samples,slotIndex=1,mdiMask=null){
  drawWidgetRaster(canvas.getContext("2d"),display(slot,state,mdiMask),slot.kind,normalizedPreviewHistory(samples,slot),100,slotIndex);
}

// Share each entity/window query across the five draft slots. No database
// query is triggered by individual HA state events; keep at most five in flight.
// Only active scene icon names are cached; at most five requests in flight.
// A stale response never replaces the currently selected icon.
class MdiPreview {
  constructor(){this.entries=new Map();this.pending=0;}
  clear(){this.entries.clear();}
  update(slots,request,onUpdate,now=Date.now()){
    const active=new Set(Object.values(slots).filter(s=>mdiSlot(s)&&validMdiName(s.icon)).map(s=>s.icon));
    for(const key of this.entries.keys())if(!active.has(key))this.entries.delete(key);
    for(const key of active){
      let entry=this.entries.get(key);
      if(!entry){entry={mask:null,known:false,pending:false,next:0};this.entries.set(key,entry);}
      if(entry.known||entry.pending||now<entry.next||this.pending>=5)continue;
      entry.pending=true;this.pending++;
      Promise.resolve().then(()=>request(key)).then(result=>{
        if(result?.samples===null){entry.known=true;return;}
        if(validMdiMask(result?.samples)){entry.mask=result.samples;entry.known=true;}
      }).catch(()=>{}).finally(()=>{
        entry.pending=false;entry.next=Date.now()+15000;this.pending--;
        // A superseded response may free a slot for a new selection.
        onUpdate();
      });
    }
  }
  mask(slot){return mdiSlot(slot)?this.entries.get(slot.icon)?.mask||null:null;}
  hint(slot){
    if(!validMdiName(slot.icon))return "Choose an MDI icon or enter its name (mdi:...).";
    const entry=this.entries.get(slot.icon);
    if(entry?.mask)return "MDI 7.4.47 · 24 × 24 pixel mask";
    if(entry?.known)return "This icon is not in the included MDI 7.4.47 library.";
    return entry?.pending?"Loading display bitmap…":"Display bitmap unavailable; retrying.";
  }
}

class GraphPreviewHistory {
  constructor(){this.entries=new Map();this.pending=0;}
  clear(){this.entries.clear();}
  update(slots,states,request,onUpdate,now=Date.now()){
    const active=new Map();
    for(const slot of Object.values(slots)){
      if(!["graph","span_graph"].includes(slot.kind)||!validEntityId(slot.entity_id))continue;
      const minutes=Number(slot.graph_minutes);
      if(!PERIODS.includes(minutes))continue;
      const number=displayNumber(states[slot.entity_id]?.state);
      if(number===null)continue;
      active.set(slot.entity_id+"|"+minutes,{entity:slot.entity_id,minutes,number});
    }
    for(const key of this.entries.keys())if(!active.has(key))this.entries.delete(key);
    for(const [key,{entity,minutes,number}] of active){
      let entry=this.entries.get(key);
      if(!entry){entry={raw:[],live:[],lastSample:-Infinity,nextQuery:0,pending:false};this.entries.set(key,entry);}
      if(now-entry.lastSample>=15000){
        entry.live.push(number);entry.live=entry.live.slice(-32);entry.lastSample=now;
      }
      if(entry.pending||now<entry.nextQuery||this.pending>=5)continue;
      entry.pending=true;this.pending++;
      const interval=minutes<=60?60000:300000;
      Promise.resolve().then(()=>request(entity,minutes)).then(result=>{
        const values=result?.samples;
        entry.raw=Array.isArray(values)&&values.length>=2&&values.length<=32&&values.every(Number.isFinite)?values:[];
      }).catch(()=>{entry.raw=[];}).finally(()=>{
        entry.pending=false;entry.nextQuery=Date.now()+interval;this.pending--;
        // Scene, source or window may have changed while the query was running.
        if(this.entries.get(key)===entry)onUpdate();
      });
    }
  }
  values(slot){
    const entry=this.entries.get(slot.entity_id+"|"+Number(slot.graph_minutes));
    return entry?(entry.raw.length?entry.raw:entry.live):[];
  }
  source(slot){
    const entry=this.entries.get(slot.entity_id+"|"+Number(slot.graph_minutes));
    return entry?.raw.length?"Recorder":entry?.pending?"loading":"live fallback";
  }
}

// The server shares a bounded cache with the dispatcher. Never substitute
// current weather for a missing forecast, and ignore abandoned requests.
class WeatherPreview {
  constructor(){this.entries=new Map();this.pending=0;}
  clear(){this.entries.clear();}
  update(slots,states,request,onUpdate,now=Date.now()){
    const active=new Set(Object.values(slots).filter(s=>s.kind==="weather"&&Object.hasOwn(FORECAST_LABELS,s.weather_period)&&
      /^weather\.[a-z0-9_]+$/.test(s.entity_id)&&states[s.entity_id]&&!["unknown","unavailable"].includes(states[s.entity_id].state)).map(s=>s.entity_id));
    for(const key of this.entries.keys())if(!active.has(key))this.entries.delete(key);
    for(const key of active){
      let entry=this.entries.get(key);
      if(!entry){entry={data:{},next:0,pending:false};this.entries.set(key,entry);}
      if(entry.pending||now<entry.next||this.pending>=5)continue;
      entry.pending=true;this.pending++;
      Promise.resolve().then(()=>request(key)).then(data=>{entry.data=data||{};}).catch(()=>{entry.data={};}).finally(()=>{
        entry.pending=false;entry.next=Date.now()+60000;this.pending--;
        if(this.entries.get(key)===entry)onUpdate();
      });
    }
  }
  state(slot,current){
    if(slot.kind!=="weather"||!Object.hasOwn(FORECAST_LABELS,slot.weather_period))return current;
    if(!current||["unknown","unavailable"].includes(current.state))return null;
    return this.entries.get(slot.entity_id)?.data?.[slot.weather_period]||null;
  }
}

// The preview asks HA for the same formatted calendar payload as the device.
class CalendarPreview {
  constructor(){this.entries=new Map();this.pending=0;}
  clear(){this.entries.clear();}
  key(s){return JSON.stringify([s.entity_id,s.calendar_view,s.calendar_period||"today",s.label||""]);}
  update(slots,states,request,onUpdate,now=Date.now()){
    const active=new Map(Object.values(slots).filter(s=>s.kind==="calendar"&&["countdown","agenda","count"].includes(s.calendar_view)&&
      /^calendar\.[a-z0-9_]+$/.test(s.entity_id)&&states[s.entity_id]&&!["unknown","unavailable"].includes(states[s.entity_id].state)).map(s=>[this.key(s),s]));
    for(const key of this.entries.keys())if(!active.has(key))this.entries.delete(key);
    for(const [key,s] of active){
      let entry=this.entries.get(key);
      if(!entry){entry={data:null,next:0,pending:false};this.entries.set(key,entry);}
      if(entry.pending||now<entry.next||this.pending>=5)continue;
      entry.pending=true;this.pending++;
      const args={entity_id:s.entity_id,view:s.calendar_view,period:s.calendar_period||"today",label:s.label||""};
      Promise.resolve().then(()=>request(args)).then(data=>{entry.data=data;}).catch(()=>{entry.data=null;}).finally(()=>{
        entry.pending=false;entry.next=Date.now()+15000;this.pending--;
        if(this.entries.get(key)===entry)onUpdate();
      });
    }
  }
  display(s,state,timezone){
    if(!s.calendar_view||s.calendar_view==="next")return calendarDisplay(s,state,timezone);
    if(!state||["unknown","unavailable"].includes(state.state))return {empty:"NO DATA"};
    const entry=this.entries.get(this.key(s));
    return entry?.data?{...entry.data,color:s.color}: {empty:entry?.pending?"LOADING":"NO DATA"};
  }
}
const STATE_OPERATORS=[["eq","Is"],["ne","Is not"]];
const conditionIsNumeric=operator=>["gt","gte","lt","lte","range"].includes(operator);
function conditionRange(c){
  if(c.operator==="range")return {...c};
  const {operator,value,...base}=c;
  return {...base,operator:"range",[operator.startsWith("g")?"above":"below"]:{value,inclusive:operator.endsWith("e")}};
}
function conditionValid(c){
  if(!c||!validEntityId(c.entity_id)||("attribute" in c&&(typeof c.attribute!=="string"||![...c.attribute].length||[...c.attribute].length>255)))return false;
  if(c.operator==="range"){
    const validBound=b=>!!b&&typeof b.inclusive==="boolean"&&(Object.hasOwn(b,"entity_id")?validEntityId(b.entity_id):Number.isFinite(b.value));
    if(!c.above&&!c.below||c.above&&!validBound(c.above)||c.below&&!validBound(c.below))return false;
    if(Number.isFinite(c.above?.value)&&Number.isFinite(c.below?.value)){
      if(c.above.value>c.below.value||c.above.value===c.below.value&&!(c.above.inclusive&&c.below.inclusive))return false;
    }
    return true;
  }
  return conditionIsNumeric(c.operator)?Number.isFinite(c.value):STATE_OPERATORS.some(([op])=>op===c.operator)&&typeof c.value==="string"&&c.value.length>0&&[...c.value].length<=255;
}
function conditionSummary(c,hass,t=(key,values)=>translateMessage({},key,values)){
  const entityLabel=id=>hass?.states?.[id]?.attributes?.friendly_name||id||t("Choose entity");
  const prefix=entityLabel(c.entity_id)+(c.attribute?" · "+c.attribute:"");
  if(!conditionIsNumeric(c.operator))return t(c.operator==="ne"?"{entity} is not {value}":"{entity} is {value}",{entity:prefix,value:c.value||"…"});
  const range=conditionRange(c),parts=[];
  for(const [key,label] of [["above","above"],["below","below"]]){
    const b=range[key];
    if(b)parts.push(t(key==="above"?(b.inclusive?"above or equal to {value}":"above {value}"):(b.inclusive?"below or equal to {value}":"below {value}"),{value:b.entity_id!==undefined?entityLabel(b.entity_id):b.value??"…"}));
  }
  return prefix+" · "+(parts.join(t(" and "))||t("Choose limits"));
}
function normalizeColorInput(value){
  const match=String(value).trim().match(/^#?([0-9a-f]{6})$/i);
  return match?"#"+match[1].toUpperCase():null;
}

function reorderRotationStep(steps,from,to){
  if(!Number.isInteger(from)||!Number.isInteger(to)||from<0||to<0||from>=steps.length||to>=steps.length||from===to)return false;
  // Moving past only identical steps would leave the saved playlist unchanged.
  if(steps.slice(Math.min(from,to),Math.max(from,to)+1).every(step=>JSON.stringify(step)===JSON.stringify(steps[from])))return false;
  steps.splice(to,0,steps.splice(from,1)[0]);return true;
}
function moveRotationStep(steps,index,delta){return reorderRotationStep(steps,index,index+delta);}
function independentSlots(slots){
  return !!slots&&[1,2,3,4,5].every(i=>slots[i]&&!MULTI_ORB_KINDS.includes(slots[i].kind));
}
function swapSceneSlots(slots,from,to){
  if(!independentSlots(slots)||![from,to].every(i=>Number.isInteger(i)&&i>=1&&i<=5)||from===to||
    JSON.stringify(slots[from])===JSON.stringify(slots[to]))return false;
  [slots[from],slots[to]]=[slots[to],slots[from]];return true;
}
function swapSlotPreferences(map,from,to){
  const a=map.get(from),b=map.get(to),hasA=map.has(from),hasB=map.has(to);
  if(hasB)map.set(from,b);else map.delete(from);
  if(hasA)map.set(to,a);else map.delete(to);
}

// One pointer gesture per rendered list. Dedicated handles preserve normal
// button clicks, text selection and touch scrolling everywhere else.
class PointerReorder {
  constructor(targets,canMove,move,scrollHost=null){
    this.targets=targets;this.canMove=canMove;this.move=move;this.scrollHost=scrollHost;this.active=null;
  }
  bind(handle,index){
    handle.addEventListener("pointerdown",e=>{
      if(this.active||!e.isPrimary||e.button!==0||!this.canMove()||!handle.isConnected)return;
      try{handle.setPointerCapture(e.pointerId);}catch{return;}
      e.preventDefault();
      const escape=e=>{if(e.key==="Escape"){e.preventDefault();this.cancel();}};
      const blur=()=>this.cancel();
      this.active={handle,index,id:e.pointerId,x:e.clientX,y:e.clientY,dragging:false,target:-1,escape,blur};
      handle.ownerDocument.addEventListener("keydown",escape);
      handle.ownerDocument.defaultView?.addEventListener("blur",blur);
    });
    handle.addEventListener("pointermove",e=>{
      const a=this.active;
      if(!a||a.id!==e.pointerId||a.handle!==handle)return;
      if(!this.canMove()||!handle.isConnected){this.cancel();return;}
      if(!a.dragging&&Math.hypot(e.clientX-a.x,e.clientY-a.y)<6)return;
      a.dragging=true;e.preventDefault();
      this.targets[index].classList.add("reorder-source");
      this.mark(this.targetAt(e));
      if(a.frame!=null){handle.ownerDocument.defaultView?.cancelAnimationFrame(a.frame);a.frame=null;}
      a.position={clientX:e.clientX,clientY:e.clientY};this.scrollNearEdge();
    });
    handle.addEventListener("pointerup",e=>{
      const a=this.active;
      if(!a||a.id!==e.pointerId||a.handle!==handle)return;
      const to=a.dragging&&this.canMove()&&handle.isConnected?this.targetAt(e):-1;
      this.cancel();
      if(to>=0&&to!==index)this.move(index,to);
    });
    for(const event of ["pointercancel","lostpointercapture"])handle.addEventListener(event,e=>{
      if(this.active?.id===e.pointerId&&this.active.handle===handle)this.cancel();
    });
  }
  targetAt(e){
    // Hit-test independently of pointer capture; reject obscured or off-list
    // targets (including the sticky header and save footer).
    const root=this.active.handle.getRootNode();
    const hit=typeof root.elementFromPoint==="function"?root.elementFromPoint(e.clientX,e.clientY):null;
    return hit?this.targets.findIndex(target=>target.isConnected&&target.contains(hit)):-1;
  }
  mark(to){
    const a=this.active;
    if(a.target>=0)this.targets[a.target].classList.remove("reorder-target");
    a.target=to!==a.index?to:-1;
    if(a.target>=0)this.targets[a.target].classList.add("reorder-target");
  }
  scrollNearEdge(){
    const a=this.active,host=this.scrollHost,win=a?.handle.ownerDocument.defaultView;
    if(!a?.dragging||!a.position||!host||!win?.requestAnimationFrame||a.frame!=null)return;
    const rect=host.getBoundingClientRect(),{clientX:x,clientY:y}=a.position;
    const top=Math.max(0,rect.top),bottom=Math.min(win.innerHeight,rect.bottom);
    if(x<rect.left||x>rect.right||y<top||y>bottom||bottom-top<200)return;
    // Leave room for the sticky header and save controls. Holding the grip
    // near an edge scrolls long playlists without changing the draft.
    const delta=y<top+84?-Math.ceil((top+84-y)/7):y>bottom-84?Math.ceil((y-bottom+84)/7):0;
    if(!delta)return;
    a.frame=win.requestAnimationFrame(()=>{
      a.frame=null;
      if(this.active!==a||!this.canMove()||!a.handle.isConnected){if(this.active===a)this.cancel();return;}
      const before=host.scrollTop;
      host.scrollTop+=delta;
      if(host.scrollTop!==before){this.mark(this.targetAt(a.position));this.scrollNearEdge();}
    });
  }
  cancel(){
    const a=this.active;if(!a)return;
    this.active=null;
    if(a.frame!=null)a.handle.ownerDocument.defaultView?.cancelAnimationFrame(a.frame);
    this.targets[a.index].classList.remove("reorder-source");
    if(a.target>=0)this.targets[a.target].classList.remove("reorder-target");
    a.handle.ownerDocument.removeEventListener("keydown",a.escape);
    a.handle.ownerDocument.defaultView?.removeEventListener("blur",a.blur);
    if(a.handle.hasPointerCapture(a.id))a.handle.releasePointerCapture(a.id);
  }
}
function reorderHandle(title){
  const handle=el("span","⠿","reorder-handle");
  handle.title=title;handle.setAttribute("aria-hidden","true");return handle;
}

const MAX_SCENE_FILE_BYTES=65536;
const MAX_CONFIGURATION_FILE_BYTES=2*1024*1024;
function sceneFile(scene){
  return JSON.stringify({format:"orbdeck.scene",version:Object.values(scene.slots).some(mdiSlot)?4:Object.values(scene.slots).some(hasTextFormat)?3:Object.values(scene.slots).some(s=>s.kind==="countdown")?2:1,scene:{name:scene.name,slots:scene.slots}},null,2)+"\n";
}
function sceneFilename(name){
  return "orbdeck-"+(name.replace(/[^a-zA-Z0-9_-]+/g,"-").replace(/^-+|-+$/g,"").slice(0,40)||"scene")+".json";
}

// Duplicate only editable non-secret settings. New fields get fresh IDs on save.
function duplicateApiSource(draft,names){
  const used=new Set(names.map(n=>n.trim().toLowerCase()));
  const base=(draft.name.trim()||"Source");
  let n=1,name;
  do{const suffix=n===1?" copy":" copy "+n;name=base.slice(0,60-suffix.length)+suffix;n++;}while(used.has(name.toLowerCase()));
  return {name,url:draft.url,format:draft.format,interval:draft.interval,headers_mode:"clear",
    fields:draft.fields.map(({name,type,path,unit})=>({name,type,path,unit}))};
}
const DESIGNER_LANGUAGES=new Set(["en","de","fr","es","it","nl","pl"]);
const DESIGNER_TRANSLATION_VERSION="1.0.0-beta.14";
const designerCatalogs=new Map();
const NATIVE_ERROR_MESSAGES={"entity_required":"Select an entity.","invalid_weather_entity":"Select a weather entity.","invalid_weather_period":"Select a valid weather period.","invalid_date_language":"Select a valid weekday language.","invalid_analog_settings":"Choose a valid IANA time zone or local.","invalid_calendar_entity":"Select a calendar entity.","invalid_calendar_label":"The label must contain at most 10 characters.","invalid_widget_icon":"Select an OrbDeck symbol or an MDI icon from the included library (7.4.47).","invalid_entity_id":"Select a valid entity.","invalid_widget_text":"Label may contain up to 10 characters and unit up to 7.","invalid_graph_settings":"Select a valid history period and automatic scale setting.","invalid_range":"Maximum must be greater than minimum; both must be finite.","invalid_spanning_scene":"Multi-Orb widgets require identical settings on all five orbs. Use the visual designer.","invalid_multi_text":"Enter 1–32 characters of static text or choose an entity.","invalid_thresholds":"Threshold must be finite.","invalid_status_states":"States must be distinct and non-empty.","reserved_status":"unknown and unavailable are reserved for missing data handling.","duplicate_threshold":"Each threshold must be unique.","too_many_rules":"At most ten rules per orb.","invalid_rule":"Invalid rule or color.","invalid_decimals":"Decimal places must be a whole number between 0 and 4.","invalid_scene_name":"Name must contain 1 to 40 characters.","duplicate_scene_name":"This scene name already exists.","rotation_limit":"At most 40 playlist steps.","invalid_rotation_scene":"This scene is not available.","invalid_rotation_duration":"Duration must be a whole number from 5 to 3600 seconds.","invalid_empty_display":"Choose a valid display mode and 1–8 characters for custom text.","invalid_color":"Invalid RGB color.","invalid_calendar_view":"Invalid calendar view or period.","invalid_countdown_settings":"Invalid countdown settings.","invalid_countdown_target":"Enter a valid ISO target date and time.","invalid_countdown_entity":"Select a valid entity for the chosen countdown source.","invalid_text_format":"Invalid text formatting.","scene_limit":"At most 100 scenes in the shared library.","last_scene":"The last scene cannot be deleted.","delete_cancelled":"Deletion cancelled.","catalog_conflict":"The shared scene library changed. Reopen configuration before saving.","no_devices":"No compatible OrbDeck actions found. Connect the ESPHome device and install current firmware.","already_configured":"This OrbDeck is already configured."};
const designerLanguage=hass=>{
  const locale=String(hass?.locale?.language||hass?.language||"en").toLowerCase().split(/[-_]/)[0];
  return DESIGNER_LANGUAGES.has(locale)?locale:"en";
};
function translateMessage(catalog,key,values={}){
  const translated=catalog&&Object.hasOwn(catalog,key)&&typeof catalog[key]==="string"?catalog[key]:key;
  return translated.replace(/\{([a-zA-Z_][a-zA-Z_0-9]*)\}/g,(match,name)=>Object.hasOwn(values,name)?String(values[name]):match);
}
async function loadDesignerCatalog(language){
  if(language==="en")return {};
  if(!DESIGNER_LANGUAGES.has(language))return {};
  if(!designerCatalogs.has(language))designerCatalogs.set(language,(async()=>{
    const result=await fetch("/orbdeck-editor-assets/locales/"+language+".json?v="+DESIGNER_TRANSLATION_VERSION);
    if(!result.ok)throw Error("Unable to load OrbDeck language catalog");
    const catalog=await result.json();
    if(!catalog||typeof catalog!=="object"||Array.isArray(catalog))throw Error("Invalid OrbDeck language catalog");
    return catalog;
  })().catch(error=>{designerCatalogs.delete(language);throw error;}));
  return designerCatalogs.get(language);
}
class OrbDeckEditor extends HTMLElement {
  tr(key,values){return translateMessage(this._messages,key,values);}
  displayValue(value){return typeof value==="number"&&Number.isFinite(value)?new Intl.NumberFormat(this._language||"en",{maximumFractionDigits:20,useGrouping:false}).format(value):String(value);}
  errorText(message){const raw=String(message);return this.tr(Object.hasOwn(NATIVE_ERROR_MESSAGES,raw)?NATIVE_ERROR_MESSAGES[raw]:raw);}
  localChoices(choices){return choices.map(([value,label])=>[value,this.tr(label)]);}
  async updateLanguage(){
    const language=designerLanguage(this._hass);
    if(this._language===language){
      if(this._languageLoading&&this._languageLoading!==language){this._languageGeneration=(this._languageGeneration||0)+1;this._languageLoading=null;}
      this._pendingLanguage=null;
      return;
    }
    if(this._languageLoading===language)return;
    const generation=(this._languageGeneration||0)+1;
    this._languageGeneration=generation;this._languageLoading=language;
    let catalog;
    try{catalog=await loadDesignerCatalog(language);}
    catch{catalog={};}
    if(this._languageGeneration!==generation)return;
    if(designerLanguage(this._hass)!==language){this._languageLoading=null;return;}
    this._languageLoading=null;
    this._pendingLanguage={language,catalog};
    this.applyLanguage();
  }
  applyLanguage(){
    if(!this._pendingLanguage||designerLanguage(this._hass)!==this._pendingLanguage.language||this.busy||this.shadowRoot?.querySelector("dialog[open]")||this.reorderGesture?.active)return;
    // Rerender closures retain unsaved local data, selections and mapping drafts.
    if(this.view!=="scenes"&&this.localeViewBusy?.())return;
    const {language,catalog}=this._pendingLanguage;
    const previous=this._messages||{};
    this._pendingLanguage=null;this._language=language;this._messages=catalog;
    // Keep an existing status message (and unknown diagnostics) instead of
    // discarding it merely because the user changed language.
    if(this.message?.textContent){
      const shown=this.message.textContent;
      const matches=Object.keys(previous).filter(key=>previous[key]===shown);
      this.message.textContent=this.tr(matches.length===1?matches[0]:shown);
    }
    if(!this.started)return;
    for(const [button,key] of [[this.sceneTab,"Scenes"],[this.rotationTab,"Rotation"],[this.sourcesTab,"Data Sources"],[this.devicesTab,"Devices"],[this.backupTab,"Backup"]])if(button)button.textContent=this.tr(key);
    this.nav?.setAttribute("aria-label",this.tr("OrbDeck navigation"));
    if(this.view==="scenes")this.render();else this.localeViewRender?.();
  }

  constructor(){super();this.attachShadow({mode:"open"});this.entries=[];this.scenes=[];this.draft=null;this.selectedSlot=1;this.dirty=false;this.busy=false;this.saveFeedback=null;this.previewHistory=new GraphPreviewHistory();this.weatherPreview=new WeatherPreview();this.calendarPreview=new CalendarPreview();this.mdiPreview=new MdiPreview();this.unitModes=new Map();this.numericOnly=new Map();this.sceneSelectedId=null;this.sceneSelectedSlot=1;this.sceneSelectionInitialized=false;this.templateSetup=null;this.rotationSelectedId=null;this.sourceSelectedId=null;}
  set hass(value){this._hass=value;if(!this.started&&this.isConnected){this.started=true;this.build();this.loadEntries();}
    if(this.started){if(this._pendingLanguage?.language===designerLanguage(value))this.applyLanguage();else this.updateLanguage();}
    if(this.entitySelector)this.entitySelector.hass=value;
    for(const picker of this.shadowRoot.querySelectorAll("ha-selector"))picker.hass=value;
    if(this.menuButton)this.menuButton.hass=value;
    if(this.view==="rotation")this.updateConditionHints();
    this.redraw();}
  get hass(){return this._hass;}
  connectedCallback(){if(this._hass&&!this.started){this.started=true;this.build();this.loadEntries();this.updateLanguage();}}
  disconnectedCallback(){this.cancelReorder();this.rotationConditionHints=[];this.started=false;clearInterval(this.devicesTimer);clearInterval(this.marqueeTimer);clearInterval(this.previewTimer);clearInterval(this.analogTimer);this.previewHistory.clear();this.weatherPreview.clear();this.calendarPreview.clear();this.mdiPreview?.clear();}
  set narrow(value){this._narrow=value;if(this.menuButton)this.menuButton.narrow=value;}
  ws(type,data={}){return this._hass.callWS({type:"orbdeck/editor/"+type,...data});}
  build(){
    this.cancelReorder();clearInterval(this.devicesTimer);
    clearInterval(this.previewTimer);this.previewTimer=setInterval(()=>{this.applyLanguage();this.redraw();},15000);
    clearInterval(this.analogTimer);this.analogTimer=setInterval(()=>this.redrawAnalog(),1000);
    clearInterval(this.marqueeTimer);this.marqueeTimer=setInterval(()=>{if(this.view==="scenes"&&this.draft?.slots["1"]?.kind==="span_text")this.redrawMarquee();},250);
    this.shadowRoot.replaceChildren();
    const style=el("style");style.textContent=`
      :host{display:block;color:var(--primary-text-color);font-family:var(--paper-font-body1_-_font-family,Roboto,sans-serif);height:100%;overflow:auto}
      header{position:sticky;top:0;background:var(--app-header-background-color,var(--primary-color));color:var(--app-header-text-color,#fff);padding:16px;display:flex;align-items:center;gap:14px;z-index:2}
      header h1{font-size:20px;margin:0;font-weight:500} main{max-width:1120px;margin:auto;padding:20px;box-sizing:border-box}
      .navigation{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:16px;border-bottom:1px solid var(--divider-color);padding-bottom:10px}
      .navigation button{border-color:transparent;background:transparent}
      .navigation button[aria-current=page]{color:var(--primary-color);border-color:var(--primary-color);background:var(--card-background-color)}
      .bar{display:flex;flex-wrap:wrap;gap:12px;align-items:end;margin-bottom:16px}.bar label{flex:1;min-width:145px}
      .panel{border:1px solid var(--divider-color,#444);border-radius:14px;padding:18px;background:var(--card-background-color);margin-bottom:16px}
      .orbs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
      .orb{background:transparent!important;border:2px solid transparent;padding:4px;min-width:0;cursor:pointer;color:inherit}
      .orb-slot{display:flex;flex-direction:column;align-items:stretch;min-width:0;border-radius:12px}
      .orb-slot .orb{width:100%}
      .reorder-handle{display:flex;align-items:center;justify-content:center;min-height:36px;min-width:28px;touch-action:none;user-select:none;cursor:grab;color:var(--secondary-text-color);font-size:23px;line-height:1;border-radius:6px}
      @media(pointer:coarse){.reorder-handle{min-height:44px}}
      .reorder-handle:hover{color:var(--primary-color);background:var(--secondary-background-color)}
      .reorder-source{opacity:.55}.reorder-source .reorder-handle{cursor:grabbing}
      .reorder-target{outline:2px dashed var(--primary-color);outline-offset:2px;background:color-mix(in srgb,var(--primary-color) 10%,transparent)}
      .scene-move button{padding:8px 12px}
      .orb.active{border-color:var(--primary-color);border-radius:12px}.orb canvas{display:block;width:100%;aspect-ratio:1;border-radius:50%;image-rendering:pixelated}.orb span{display:block;margin-top:8px;font-size:12px}
      label{display:flex;flex-direction:column;gap:6px;font-size:13px;font-weight:500;min-width:0}
      input,select,button{font:inherit;color:inherit;box-sizing:border-box}
      input:not([type=checkbox]),select{background:var(--secondary-background-color);border:1px solid var(--divider-color,#888);border-radius:6px;padding:10px;width:100%;min-width:0}
      button{border:1px solid var(--divider-color,#888);background:var(--card-background-color);border-radius:8px;padding:10px 14px;cursor:pointer}
      button.danger{color:var(--error-color,#f44)}
      button.primary{background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:transparent}button:disabled{opacity:.5;cursor:default}
      .fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px 16px;align-items:start}
      .field{display:flex;flex-direction:column;gap:7px;min-width:0;font-size:13px;font-weight:500}
      .field ha-selector{display:block;width:100%;min-width:0}
      .countdown-date-controls{display:flex;flex-wrap:wrap;gap:12px;align-items:flex-start}
      .countdown-date-field{flex:1 1 200px;min-width:0;display:flex;flex-direction:column;gap:6px}
      .countdown-date-field ha-selector{width:100%;min-width:0}
      .countdown-mode-toggle{align-self:flex-start;padding:6px 10px}
      .full{grid-column:1/-1}
      .scene-actions{display:flex;gap:8px;align-items:end;flex-wrap:wrap}
      .scene-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;align-items:start}
      .template-choices{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:10px;margin-bottom:16px}
      .template-choice{display:flex;flex-direction:column;align-items:flex-start;text-align:left;gap:6px;white-space:normal;min-width:0}
      .template-choice[aria-pressed=true]{border-color:var(--primary-color);background:color-mix(in srgb,var(--primary-color) 8%,var(--card-background-color))}
      .template-layout{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 16px}
      .template-slot{flex:1 1 124px;min-width:0;border:1px solid var(--divider-color);border-radius:8px;padding:10px;display:flex;flex-direction:column;gap:4px}
      .template-setup{display:flex;flex-direction:column;gap:14px}
      .template-actions{display:flex;flex-wrap:wrap;align-items:center;gap:12px}
      .template-actions .helper{flex:1 1 200px}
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
      .rotation-page .rotation-row{display:grid;grid-template-columns:38px minmax(0,1fr) minmax(80px,120px) auto;gap:8px;align-items:end;margin:12px 0}
      .rotation-row .step-marker{display:flex;flex-direction:column;align-items:center;align-self:stretch;justify-content:center;gap:2px}
      .rotation-row .step-number{align-self:center;color:var(--secondary-text-color);font-variant-numeric:tabular-nums}
      .rotation-row .step-actions{display:flex;gap:4px;flex-wrap:wrap}
      .step-actions button{padding:9px 10px}
      .rotation-condition{grid-column:2/-1;display:flex;flex-direction:column;gap:12px;padding:12px;border:1px solid var(--divider-color,#444);border-radius:8px;background:var(--secondary-background-color)}
      .condition-summary{display:flex;align-items:center;text-align:left;gap:12px;width:100%;min-width:0}
      .condition-summary .condition-description{flex:1;min-width:0;overflow-wrap:anywhere;display:flex;flex-direction:column;gap:4px}
      .condition-details{display:flex;flex-direction:column;gap:14px;padding:4px}
      .condition-limits{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
      .condition-limit{display:flex;flex-direction:column;gap:12px;border:0;border-top:1px solid var(--divider-color);padding:12px 0 0;margin:0;min-width:0}
      .condition-limit legend{font-weight:600;padding:0 6px 0 0}
      .condition-limit .check-row input[type=radio]{width:auto;margin:0;padding:0;accent-color:var(--primary-color)}
      .condition-actions{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:8px}
      .condition-state{overflow-wrap:anywhere}
      @media(max-width:650px){.condition-limits{grid-template-columns:1fr}}
      @media(max-width:600px){.rotation-page .rotation-row{grid-template-columns:34px minmax(0,1fr) 90px}.rotation-row .step-actions{grid-column:2/-1}}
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
      .check-row input{width:auto;margin:0;accent-color:var(--primary-color)}
      .scale-row{min-height:42px}
      .unit-stack{display:flex;flex-direction:column;gap:8px}
      .actions{position:sticky;bottom:0;background:var(--primary-background-color);padding:12px 0;z-index:1;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
      .actions .helper{margin-left:auto}
      .editor-extra-actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
      .editor-extra-actions:empty,.scene-actions:empty{display:none}
      .source-field-header{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
      .source-field-title{flex:1;min-width:120px;overflow-wrap:anywhere}
      .source-field-title strong,.source-field-title .helper{display:block}
      .source-field-state{font-size:18px;font-weight:600;max-width:100%;overflow-wrap:anywhere}
      .source-field-body{margin-top:16px}
      .source-field-body[hidden]{display:none}
      .source-advanced{margin-top:18px;border-top:1px solid var(--divider-color);padding-top:14px}
      .source-advanced summary{cursor:pointer;font-size:13px;font-weight:500;margin-bottom:12px}
      .source-status{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:13px}
      .device-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,360px),1fr));gap:16px;align-items:start}
      .device-grid .panel{margin:0}.device-facts{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:12px 0 20px}
      .device-fact{display:flex;flex-direction:column;gap:4px;overflow-wrap:anywhere;min-width:0}
      .device-fact span:first-child{font-size:12px;color:var(--secondary-text-color)}
      .device-state{font-size:13px;font-weight:600}.device-state.online{color:var(--success-color,#43a047)}
      .device-state.offline{color:var(--secondary-text-color)}
      .device-controls{display:flex;flex-direction:column;gap:14px;border-top:1px solid var(--divider-color);padding-top:14px;margin-top:14px}
      .device-links{display:flex;flex-wrap:wrap;gap:14px;margin-top:16px;font-size:13px}
      .device-links a{color:var(--primary-color)}
      .source-status .ok{color:var(--success-color,#43a047)}
      .source-preview-values{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
      .source-preview-value{padding:10px;border:1px solid var(--divider-color);border-radius:8px}
      @media(max-width:600px){.source-preview-values{grid-template-columns:1fr}.actions .helper{flex-basis:100%;margin-left:0}.source-field-header{gap:8px}.source-field-state{font-size:16px}}
      .save-notice{flex:0 0 100%;box-sizing:border-box;padding:12px 14px;border:1px solid var(--divider-color);border-radius:8px;font-size:14px;font-weight:500;overflow-wrap:anywhere}
      .save-notice[hidden]{display:none}
      .save-notice.error{border-color:var(--error-color,#f44);background:color-mix(in srgb,var(--error-color,#f44) 10%,var(--primary-background-color));color:var(--error-color,#f44)}
      .orb.invalid{border-color:var(--error-color,#f44);border-radius:12px}
      .panel.invalid{outline:2px solid var(--error-color,#f44);outline-offset:-2px}
      select optgroup{font-weight:600}
      .source-field{border:1px solid var(--divider-color);border-radius:8px;padding:12px;margin:12px 0;background:var(--secondary-background-color)}.source-field .fields{margin-bottom:10px}.source-value{overflow-wrap:anywhere;white-space:pre-wrap}.source-headers{width:100%;min-height:80px;box-sizing:border-box;font:inherit;color:inherit;background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:6px;padding:10px;resize:vertical}
      .hint{color:var(--secondary-text-color);font-size:13px;margin:12px 0}.error{color:var(--error-color,#f44)}h2{font-size:18px;margin:0 0 16px}
      @media(max-width:600px){main{padding:10px}.panel{padding:10px}.orbs{gap:2px}.fields,.scene-fields{grid-template-columns:1fr}.rule,.rule.status-rule{grid-template-columns:1fr 1fr}.orb{padding:1px}}
    `;
    this.shadowRoot.append(style);
    const header=el("header");const menu=el("ha-menu-button");this.menuButton=menu;menu.hass=this._hass;menu.narrow=this._narrow;header.append(menu,el("h1","OrbDeck Designer"));this.shadowRoot.append(header);
    this.main=el("main");this.shadowRoot.append(this.main);
    this.view="scenes";this.sceneSelectedId=null;this.sceneSelectedSlot=1;this.sceneSelectionInitialized=false;this.templateSetup=null;this.draft=null;this.dirty=false;this.scenes=[];this.revision=null;this.rotationSelectedId=null;this.sourceSelectedId=null;this.rotationLeave=null;this.sourcesLeave=null;
    const nav=el("nav",undefined,"navigation");this.nav=nav;nav.setAttribute("aria-label",this.tr("OrbDeck navigation"));
    this.sceneTab=this.button(this.tr("Scenes"),()=>this.switchView("scenes"));
    this.rotationTab=this.button(this.tr("Rotation"),()=>this.switchView("rotation"));
    this.sourcesTab=this.button(this.tr("Data Sources"),()=>this.switchView("sources"));
    this.backupTab=this.button(this.tr("Backup"),()=>this.switchView("backup"));
    this.devicesTab=this.button(this.tr("Devices"),()=>this.switchView("devices"));
    nav.append(this.sceneTab,this.rotationTab,this.sourcesTab,this.devicesTab,this.backupTab);this.main.append(nav);this.updateNavigation();
    this.message=el("div","","hint");this.main.append(this.message);
    this.content=el("div");this.main.append(this.content);
    this.status(this.tr("Loading OrbDeck…"));
  }
  updateNavigation(){
    this.sceneTab.setAttribute("aria-current",this.view==="scenes"?"page":"false");
    this.rotationTab.setAttribute("aria-current",this.view==="rotation"?"page":"false");
    this.sourcesTab.setAttribute("aria-current",this.view==="sources"?"page":"false");
    this.backupTab.setAttribute("aria-current",this.view==="backup"?"page":"false");
    this.devicesTab.setAttribute("aria-current",this.view==="devices"?"page":"false");
  }
  switchView(view){
    if(this.busy||view===this.view||this.shadowRoot.querySelector("dialog[open]"))return;
    if(this.view==="scenes"){
      if(!this.allowDiscard())return;
      if(this.draft?.id&&this.draft.id===this.sceneSelectedId)this.sceneSelectedSlot=this.selectedSlot;
      this.draft=null;this.dirty=false;this.saveFeedback=null;this.templateSetup=null;
    }
    if(this.view==="rotation"&&this.rotationLeave&&!this.rotationLeave())return;
    if(this.view==="sources"&&this.sourcesLeave&&!this.sourcesLeave())return;
    this.cancelReorder();this.rotationConditionHints=[];clearInterval(this.devicesTimer);this.rotationLeave=null;this.sourcesLeave=null;this.localeViewRender=null;this.localeViewBusy=null;this.view=view;this.updateNavigation();
    this.content.replaceChildren();this.canvases=null;this.entitySelector=null;this.autoUnitOption=null;this.saveNotice=null;this.saveButton=null;this.orbButtons=[];this.settingsPanel=null;
    this.previewHistory.clear();this.weatherPreview.clear();this.calendarPreview.clear();
    if(view==="rotation"){this.status(this.tr("Create reusable scene playlists. Assign and start rotations in Devices or on the companion device page."));this.openRotationView();}
    else if(view==="sources"){this.status(this.tr("Reusable API values become Home Assistant sensors."));this.openSourcesView();}
    else if(view==="devices"){this.status(this.tr("Manage each OrbDeck independently."));this.openDevicesView();}
    else if(view==="backup"){this.status(this.tr("Export or merge the saved OrbDeck configuration."));this.openBackupView();}
    else return this.load(this.sceneSelectedId,this.sceneSelectedSlot);
  }
  status(text,error=false){if(this.message){this.message.textContent=text;this.message.className=error?"hint error":"hint";}}
  async loadEntries(){try{await this.load();}catch(e){this.status(this.errorText(e.message||String(e)),true);}}
  setSceneBusy(busy){
    if(busy)this.reorderGesture?.cancel();
    this.busy=busy;
    if(this.content){
      this.content.inert=busy;
      this.content.setAttribute("aria-busy",String(busy));
    }
    if(this.saveButton)this.saveButton.disabled=busy||!this.dirty;
  }
  async load(preferred=this.sceneSelectedId??null,selectedSlot=1){
    this.setSceneBusy(true);
    try{
      const result=await this.ws("load");this.revision=result.revision;this.scenes=result.scenes;
      let scene=this.scenes.find(s=>s.id===preferred)||null;
      // The untouched default is the first-run onboarding scene. An existing
      // customized empty display still counts as a configured layout.
      if(!this.sceneSelectionInitialized&&!scene&&preferred===null&&this.scenes.length===1){
        const only=this.scenes[0];
        if(only.id==="default"&&only.name==="Default"&&Object.values(only.slots).every(s=>s.kind==="disabled"&&(!s.empty_mode||s.empty_mode==="no_data")))scene=only;
      }
      this.sceneSelectionInitialized=true;
      this.open(scene||(!this.scenes.length?{id:null,name:"",slots:Object.fromEntries([1,2,3,4,5].map(i=>[i,fresh()]))}:null),scene?.id===preferred?selectedSlot:1);
      this.status(this.draft?this.tr("Edit a scene, then save. Changes in this preview are not sent to the orbs."):this.tr("Select a scene or create a new one."));
      return true;
    }catch(e){this.status(this.errorText(e.message||String(e)),true);}
    finally{this.setSceneBusy(false);this.render();}
  }
  open(scene,selectedSlot=1){
    if(this.draft?.id&&this.draft.id===this.sceneSelectedId)this.sceneSelectedSlot=this.selectedSlot;
    this.cancelReorder();this.templateSetup=null;this.marqueeText=null;this.lastMarqueeStep=-1;this.draft=scene?clone(scene):null;this.dirty=false;this.setSaveFeedback(null);
    this.selectedSlot=Number.isInteger(selectedSlot)&&selectedSlot>=1&&selectedSlot<=5?selectedSlot:1;
    // New/duplicate/import drafts do not replace the last saved selection.
    if(!scene||scene.id){this.sceneSelectedId=scene?.id??null;this.sceneSelectedSlot=this.selectedSlot;}
    this.previewHistory.clear();this.weatherPreview.clear();this.calendarPreview.clear();this.unitModes.clear();this.numericOnly.clear();
  }
  allowDiscard(){return !this.dirty||window.confirm(this.tr("Discard unsaved changes?"));}
  cancelReorder(){this.reorderGesture?.cancel();this.reorderGesture=null;}
  swapOrbs(from,to){
    if(this.view!=="scenes"||this.busy||!swapSceneSlots(this.draft?.slots,from,to))return false;
    swapSlotPreferences(this.unitModes,from,to);swapSlotPreferences(this.numericOnly,from,to);
    if(this.selectedSlot===from)this.selectedSlot=to;
    else if(this.selectedSlot===to)this.selectedSlot=from;
    this.change();this.status(this.tr("Unsaved scene changes."));this.render();return true;
  }
  change(){const s=this.draft?.slots[String(this.selectedSlot)];if(MULTI_ORB_KINDS.includes(s?.kind)){for(let i=1;i<=5;i++)if(i!==this.selectedSlot)this.draft.slots[String(i)]=clone(s);}this.dirty=true;if(this.saveFeedback){this.setSaveFeedback(null);this.status(this.tr("Unsaved scene changes."));}this.redraw();if(this.saveButton)this.saveButton.disabled=this.busy;}
  selectControl(choices,value,fn){const s=el("select");for(const [v,label] of choices){const o=el("option",label);o.value=v;s.append(o);}s.value=value;s.addEventListener("change",()=>fn(s.value));return s;}
  editorPanel(title){
    const panel=el("section",undefined,"panel");
    const heading=el("div",undefined,"scene-heading"),actions=el("div",undefined,"scene-actions");
    heading.append(el("h2",title),actions);panel.append(heading);
    return {panel,heading,actions};
  }
  editorActions(label,save,reload,help=this.tr("Changes are applied only after saving.")){
    const element=el("div",undefined,"actions"),notice=el("div","","save-notice");
    notice.setAttribute("role","status");notice.setAttribute("aria-live","polite");notice.hidden=true;
    const saveButton=this.button(label,save,true),reloadButton=this.button(this.tr("Reload / discard"),reload);
    const extra=el("div",undefined,"editor-extra-actions");
    element.append(notice,saveButton,reloadButton,el("span",help,"helper"),extra);
    return {element,notice,saveButton,reloadButton,extra};
  }
  renderFeedback(notice,feedback){
    if(!notice)return;
    notice.hidden=!feedback;
    notice.textContent=feedback?feedback.text:"";
    notice.className="save-notice"+(feedback?.error?" error":"");
  }
  widgetTypeControl(value,fn){
    const select=el("select");
    for(const [name,kinds] of WIDGET_GROUPS){
      const target=name?el("optgroup"):select;
      if(name)target.label=this.tr(name);
      for(const kind of [...kinds].sort((a,b)=>this.tr(KIND_NAMES[a]).localeCompare(this.tr(KIND_NAMES[b]),this._language||"en"))){const option=el("option",this.tr(KIND_NAMES[kind]));option.value=kind;target.append(option);}
      if(name)select.append(target);
    }
    select.value=value;
    select.addEventListener("change",()=>fn(select.value));
    return select;
  }
  field(parent,title,control,help="",full=false){
    const l=el("label",title,"field"+(full?" full":""));l.append(control);
    if(help)l.append(el("span",help,"helper"));parent.append(l);return control;
  }
  entityField(parent,s){
    const wrap=el("div",undefined,"field full");parent.append(wrap);
    const numeric=["gauge","progress","graph","span_progress","span_value","span_graph"].includes(s.kind);
    const onlyNumeric=s.kind==="countdown"?false:(this.numericOnly.get(this.selectedSlot)??numeric);
    const host=el("div");wrap.append(host);
    const mount=()=>{
      if(!host.isConnected)return;
      host.replaceChildren();
      const picker=el("ha-selector");picker.hass=this._hass;picker.label=this.tr("Source entity");
      picker.value=s.entity_id||undefined;picker.required=!["span_text","text"].includes(s.kind);
      const include=onlyNumeric?Object.entries(this._hass.states||{}).filter(([id,state])=>
        id===s.entity_id||finite(state.state)||(["unknown","unavailable"].includes(state.state)&&
          ["sensor","number","input_number","counter"].includes(id.split(".")[0]))).map(([id])=>id):undefined;
      picker.selector={entity:s.kind==="countdown"&&s.countdown_source==="timer"?{domain:"timer"}:["weather","calendar"].includes(s.kind)?{domain:s.kind}:include?{include_entities:include}:{}};
      picker.addEventListener("value-changed",e=>{
        e.stopPropagation();const value=typeof e.detail?.value==="string"?e.detail.value:"";
        if(value===s.entity_id)return;
        s.entity_id=value;this.change();this.render();
      });
      this.entitySelector=picker;host.append(picker);
    };
    if(customElements.get("ha-selector")){host.textContent=this.tr("Loading entity selector…");queueMicrotask(mount);}
    else {
      host.textContent=this.tr("Loading Home Assistant entity picker…");
      ensureSelector().then(mount).catch(()=>{
        if(!host.isConnected)return;
        host.replaceChildren();
        this.field(host,this.tr("Source entity ID"),this.input(s.entity_id,v=>{s.entity_id=v;this.change();}),this.tr("Native picker unavailable. Enter the complete entity ID or retry."));
        host.append(this.button(this.tr("Retry native picker"),()=>this.render()));
      });
    }
    if(!["weather","calendar","countdown"].includes(s.kind)){const check=el("label",undefined,"check-row");check.append(this.input(onlyNumeric,v=>{this.numericOnly.set(this.selectedSlot,v);this.render();},"checkbox"),el("span",this.tr("Show numeric sources only")));wrap.append(check);}
    wrap.append(el("span",s.kind==="countdown"?this.tr("Search by entity name or ID."):this.tr("Search by entity name or ID. Numeric widgets require a numeric state."),"helper"));
  }
  symbolField(parent,s){
    const choices=[...this.localChoices(WIDGET_ICON_CHOICES),["mdi",this.tr("Material Design Icon (MDI)")]];
    this.field(parent,this.tr("Symbol"),this.selectControl(choices,mdiSlot(s)?"mdi":s.icon||"none",value=>{
      s.icon=value==="mdi"?"mdi:":value;
      this.change();this.render();
    }),this.tr("Optional symbol, using the configured accent and threshold colors."));
    if(!mdiSlot(s))return;
    const host=el("div",undefined,"field");
    parent.append(host);
    const hint=el("span",this.tr(this.mdiPreview?.hint(s)||"Choose an MDI icon."),"helper");
    this.mdiHint={node:hint,slot:s};
    const setName=(value,manual=false)=>{
      if(!host.isConnected||this.busy)return;
      value=typeof value==="string"?value.trim():"";
      const next=value.startsWith("mdi:")?value:manual&&value&&!value.includes(":")?"mdi:"+value:"mdi:";
      if(next===s.icon)return;
      s.icon=next;this.change();
    };
    const manual=()=>{
      if(!host.isConnected)return;
      host.replaceChildren();
      this.field(host,this.tr("MDI icon name"),this.input(s.icon==="mdi:"?"":s.icon,v=>setName(v,true),"text",{maxLength:68,placeholder:"mdi:thermometer",disabled:this.busy}));
      host.append(hint,this.button(this.tr("Use icon picker"),load));
    };
    const mount=()=>{
      if(!host.isConnected)return;
      const picker=el("ha-selector");picker.hass=this._hass;picker.label=this.tr("MDI icon");
      picker.selector={icon:{}};picker.required=true;picker.disabled=this.busy;
      picker.value=validMdiName(s.icon)?s.icon:undefined;
      picker.addEventListener("value-changed",e=>{e.stopPropagation();setName(e.detail?.value);});
      host.replaceChildren(picker,hint,this.button(this.tr("Enter MDI name"),manual));
    };
    const load=()=>{
      host.replaceChildren(el("span",this.tr("Loading Home Assistant icon picker…"),"helper"));
      if(customElements.get("ha-selector"))queueMicrotask(mount);
      else ensureSelector().then(mount).catch(manual);
    };
    load();
  }
  countdownTargetField(parent,s){
    const wrapper=el("div",undefined,"field full"),host=el("div",undefined,"field");
    wrapper.append(el("span",this.tr("Target date and time")),host);parent.append(wrapper);
    let generation=0;
    const modeButton=(label,fn)=>{const button=this.button(label,fn);button.className="countdown-mode-toggle";return button;};
    const manual=(unavailable=false)=>{
      if(!host.isConnected)return;
      generation++;host.replaceChildren();
      this.field(host,this.tr("ISO date/time"),this.input(s.countdown_target||"",v=>{
        s.countdown_target=v.trim();this.change();
      },"text",{maxLength:40,placeholder:"2027-01-01T00:00:00+01:00"}),this.tr("Without an offset, uses Home Assistant's time zone. Append Z or +01:00 for an explicit offset."));
      if(unavailable)host.append(el("span",this.tr("Native date/time selectors unavailable. You can enter the target manually."),"helper"));
      host.append(modeButton(unavailable?this.tr("Retry native picker"):this.tr("Use date/time picker"),load));
    };
    const mount=()=>{
      if(!host.isConnected)return;
      const parts=countdownPickerParts(s.countdown_target);
      if(!parts){manual();return;}
      host.replaceChildren();
      const row=el("div",undefined,"countdown-date-controls");
      for(const field of ["date","time"]){
        // HA renders the date label inside its input, but the time label
        // above its fields. Use matching external labels to align field tops.
        const title=field==="date"?this.tr("Date"):this.tr("Time"),column=el("div",undefined,"countdown-date-field");
        column.setAttribute("role","group");column.setAttribute("aria-label",title);
        const picker=el("ha-selector");picker.hass=this._hass;picker.setAttribute("aria-label",title);
        picker.selector=field==="date"?{date:{}}:{time:{}};picker.required=true;
        picker.value=parts[field]||undefined;
        picker.addEventListener("value-changed",e=>{
          e.stopPropagation();
          if(!picker.isConnected||this.busy)return;
          let value=typeof e.detail?.value==="string"?e.detail.value:"";
          if(field==="time"&&/^\d{2}:\d{2}$/.test(value))value+=":00";
          if(value===parts[field])return;
          parts[field]=value;
          if(field==="time")parts.fraction="";
          // A cleared date or time leaves an incomplete draft, never the old
          // valid target. The normal save validation will reject it.
          s.countdown_target=countdownPickerValue(parts);picker.value=value||undefined;
          this.change();
        });
        column.append(el("span",title),picker);row.append(column);
      }
      host.append(row,el("span",parts.offset?this.tr("Uses explicit UTC offset {offset}.",{offset:parts.offset==="Z"?"+00:00":parts.offset}):this.tr("Uses Home Assistant's time zone ({zone}).",{zone:this._hass.config?.time_zone||"UTC"}),"helper"),modeButton(this.tr("Enter ISO date/time manually"),()=>manual()));
    };
    const load=()=>{
      if(!host.isConnected)return;
      const current=++generation;
      host.textContent=this.tr("Loading Home Assistant date/time picker…");
      host.append(modeButton(this.tr("Enter ISO date/time manually"),()=>manual()));
      const ready=()=>{if(current===generation)mount();};
      if(customElements.get("ha-selector"))queueMicrotask(ready);
      else ensureSelector().then(ready).catch(()=>{if(current===generation)manual(true);});
    };
    // Keep an invalid ISO draft editable instead of letting the native picker
    // normalize it into a different date. Complete or partial picker values
    // reopen normally when switching widgets.
    if(countdownPickerParts(s.countdown_target))load();else manual();
  }
  unitField(parent,s){
    const stack=el("div",undefined,"unit-stack");
    const mode=this.unitModes.get(this.selectedSlot)??unitMode(s.unit);
    const autoLabel=()=>this._hass.states?.[s.entity_id]?.attributes?.[s.kind==="weather"?"temperature_unit":"unit_of_measurement"]||this.tr("no unit");
    const choice=this.selectControl([["auto",this.tr("Auto from entity ({unit})",{unit:autoLabel()})],["preset",this.tr("Choose preset")],["custom",this.tr("Custom text")]],mode,v=>{
      this.unitModes.set(this.selectedSlot,v);
      const current=this._hass.states?.[s.entity_id]?.attributes?.[s.kind==="weather"?"temperature_unit":"unit_of_measurement"];
      if(v==="auto")s.unit="";
      else if(v==="preset")s.unit=presets.has(s.unit)?s.unit:presets.has(current)?current:"%";
      this.change();this.render();
    });
    this.autoUnitOption=choice.options[0];stack.append(choice);
    if(mode==="preset"){
      const select=el("select");
      select.setAttribute("aria-label",this.tr("Preset unit"));
      const sourceUnit=this._hass.states?.[s.entity_id]?.attributes?.[s.kind==="weather"?"temperature_unit":"unit_of_measurement"];
      const groups=[...supportedUnits].sort((a,b)=>Number(b[1].includes(sourceUnit))-Number(a[1].includes(sourceUnit)));
      for(const [name,units] of groups){const group=el("optgroup");group.label=this.tr(name)+(units.includes(sourceUnit)?this.tr(" · entity unit"):"");for(const unit of units){const o=el("option",unit);o.value=unit;group.append(o);}select.append(group);}
      select.value=s.unit;select.addEventListener("change",()=>{s.unit=select.value;this.change();});stack.append(select);
    }else if(mode==="custom"){
      const input=this.input(s.unit,v=>{s.unit=v;this.change();},"text",{maxLength:7,placeholder:this.tr("e.g. RPM")});
      input.setAttribute("aria-label",this.tr("Custom display unit"));stack.append(input);
    }
    this.field(parent,this.tr("Display unit"),stack,this.tr("Auto uses the selected entity’s unit. Presets and custom text only change the label, not the value (max. 7 glyphs)."));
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
    button.append(swatch,code,el("span",this.tr("Edit"),"color-edit"));wrap.append(button);
    return wrap;
  }
  openColorDialog(original,onChange,trigger){
    if(this.busy||this.shadowRoot.querySelector("dialog[open]"))return;
    const priorDirty=this.dirty;
    let committed=colorHex(original).toUpperCase(), hsv=rgbToHsv(colorArray(committed));
    let wheel, accepted=false, previewed=false;
    const dialog=el("dialog",undefined,"color-dialog");
    dialog.setAttribute("aria-label",this.tr("Choose accent color"));
    dialog.append(el("h2",this.tr("Choose color")));
    const host=el("div",this.tr("Loading Home Assistant color wheel…"),"wheel-host");
    dialog.append(host);
    const swatch=el("span",undefined,"color-swatch");
    const field=el("div",undefined,"color-value");
    const hex=el("input");hex.type="text";hex.maxLength=7;hex.spellcheck=false;hex.setAttribute("aria-label",this.tr("HEX color (RRGGBB or #RRGGBB)"));
    field.append(swatch,hex);dialog.append(field);
    const brightnessLabel=el("label",undefined,"color-brightness");
    const brightnessText=el("span");const brightness=el("input");brightness.type="range";brightness.min="0";brightness.max="255";brightness.step="1";
    brightnessLabel.append(brightnessText,brightness);dialog.append(brightnessLabel);
    const swatches=el("div",undefined,"swatches");
    const quick=[...Object.values(COLORS),"#FF8C00","#FFFF00","#00CCFF","#A855F7","#FF80C0","#000000"];
    const choices=[];
    for(const color of quick){
      const b=this.button("",()=>setHex(color));b.style.backgroundColor=color;
      b.setAttribute("aria-label",this.tr("Choose {color}",{color:color.toUpperCase()}));b.title=color.toUpperCase();
      choices.push([b,color.toUpperCase()]);swatches.append(b);
    }
    dialog.append(swatches);
    const actions=el("div",undefined,"dialog-actions");
    const cancel=this.button(this.tr("Cancel"),()=>dialog.close());
    const apply=this.button(this.tr("Apply"),()=>{accepted=true;dialog.close();},true);
    actions.append(cancel,apply);dialog.append(actions);
    const preview=value=>{previewed=true;onChange(value);};
    const syncHex=(value,updateWheel=true)=>{
      committed=value.toUpperCase();swatch.style.backgroundColor=committed;
      hex.value=committed;hex.setAttribute("aria-invalid","false");apply.disabled=false;
      brightness.value=String(Math.round(hsv[2]));
      brightnessText.textContent=this.tr("Color brightness · {percent}%",{percent:Math.round(hsv[2]/255*100)});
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
      const v=normalizeColorInput(hex.value);
      const valid=v!==null;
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
      if(dialog.isConnected&&dialog.open)host.textContent=this.tr("HA color wheel unavailable. Use HEX, brightness or a preset.");
    });
  }
  decimalField(parent,s){
    const wrap=el("div",undefined,"field");
    wrap.append(el("span",this.tr("Decimal places")));
    const group=el("div",undefined,"segments");group.setAttribute("role","group");group.setAttribute("aria-label",this.tr("Decimal places"));
    for(let n=0;n<=4;n++){const b=this.button(String(n),()=>{
      s.decimals=n;for(const child of group.children)child.setAttribute("aria-pressed",String(child===b));this.change();
    });b.setAttribute("aria-pressed",String(Number(s.decimals)===n));group.append(b);}
    wrap.append(group,el("span",this.tr("Precision is reduced automatically if a value exceeds eight glyphs."),"helper"));parent.append(wrap);
  }
  input(value,fn,type="text",attrs={}){const e=el("input");e.type=type;if(type==="checkbox")e.checked=!!value;else e.value=value??"";Object.assign(e,attrs);e.addEventListener("input",()=>fn(type==="checkbox"?e.checked:type==="number"?e.valueAsNumber:e.value));return e;}
  button(label,fn,primary=false){const b=el("button",label,primary?"primary":"");b.type="button";b.addEventListener("click",fn);return b;}
  templateSourceField(parent,source,setup,onChange){
    const wrap=el("div",undefined,"field"),host=el("div");wrap.append(host,el("span",this.tr(source.hint),"helper"));parent.append(wrap);
    const current=()=>host.isConnected&&this.templateSetup===setup&&!this.busy;
    const update=value=>{
      if(!current())return;
      setup.entities[source.id]=typeof value==="string"?value.trim():"";onChange();
    };
    const mount=()=>{
      if(!current())return;
      host.replaceChildren();
      const picker=el("ha-selector");picker.hass=this._hass;picker.label=this.tr(source.name);
      picker.value=setup.entities[source.id]||undefined;
      picker.selector={entity:source.domain?{domain:source.domain}:{}};
      picker.addEventListener("value-changed",e=>{
        e.stopPropagation();
        if(!picker.isConnected||!current())return;
        update(e.detail?.value);
        const value=setup.entities[source.id]||undefined;
        if(picker.value!==value)picker.value=value;
      });
      host.append(picker);
    };
    host.textContent=this.tr("Loading Home Assistant entity picker…");
    if(customElements.get("ha-selector"))queueMicrotask(mount);
    else ensureSelector().then(mount).catch(()=>{
      if(!current())return;
      host.replaceChildren();
      this.field(host,this.tr(source.name),this.input(setup.entities[source.id]||"",update,"text",{maxLength:255}),this.tr("Native picker unavailable. Enter the complete entity ID."));
      host.append(this.button(this.tr("Retry native picker"),()=>this.render()));
    });
  }
  renderTemplateLibrary(){
    const setup=this.templateSetup;
    const {panel,actions}=this.editorPanel(this.tr("Scene templates"));
    actions.append(this.button(this.tr("Close templates"),()=>{this.templateSetup=null;this.render();}));
    panel.append(el("p",this.tr("Choose a layout, map your own entities and create an editable draft. Nothing is saved or activated yet."),"helper"));
    const choices=el("div",undefined,"template-choices");panel.append(choices);
    for(const template of SCENE_TEMPLATES){
      const choice=this.button("",()=>{
        if(this.busy||this.templateSetup!==setup||setup.id===template.id)return;
        this.templateSetup=newTemplateSetup(template.id);this.render();
      });
      choice.className="template-choice";choice.setAttribute("aria-label",this.tr(template.name));
      choice.setAttribute("aria-pressed",String(template.id===setup.id));
      choice.append(el("strong",this.tr(template.name)),el("span",this.tr(template.description),"helper"));choices.append(choice);
    }
    const template=SCENE_TEMPLATES.find(t=>t.id===setup.id);
    if(!template)return panel;
    const layout=el("div",undefined,"template-layout");
    template.slots.forEach(spec=>{
      const slot=el("div",undefined,"template-slot");
      slot.append(el("strong",this.tr(spec.name)),el("span",this.tr(KIND_NAMES[spec.settings.kind]),"helper"));layout.append(slot);
    });
    panel.append(layout);
    const form=el("div",undefined,"template-setup"),fields=el("div",undefined,"fields");
    const summary=el("span","","helper");summary.setAttribute("role","status");summary.setAttribute("aria-live","polite");
    const updateSummary=()=>{
      const missing=template.sources.filter(source=>!templateSourceValue(source,setup.entities[source.id]));
      const count=template.slots.filter(spec=>missing.some(source=>source.id===spec.source)).length;
      summary.textContent=missing.length
        ?this.tr("{missing} of {total} sources missing ({orbs} orbs).",{missing:missing.length,total:template.sources.length,orbs:count})+" "+(setup.disableMissing?this.tr("Unmapped orbs will be disabled."):this.tr("Choose missing sources in the draft or disable those orbs before saving."))
        :this.tr("All template sources selected. You can adjust every widget in the draft.");
    };
    for(const source of template.sources)this.templateSourceField(fields,source,setup,updateSummary);
    if(template.id==="printing")this.field(fields,this.tr("Remaining time source unit"),this.selectControl(this.localChoices(COUNTDOWN_UNITS),setup.durationUnit,v=>{setup.durationUnit=v;}),this.tr("Choose the unit supplied by the remaining-time entity; no conversion is assumed."));
    form.append(fields);
    const skip=el("label",undefined,"check-row");
    skip.append(this.input(setup.disableMissing,v=>{setup.disableMissing=v;updateSummary();},"checkbox"),el("span",this.tr("Disable orbs without selected sources")));
    form.append(skip);
    const footer=el("div",undefined,"template-actions"),create=this.button(this.tr("Create draft"),()=>{
      if(this.busy||!this.revision||this.scenes.length>=100||this.templateSetup!==setup||!this.allowDiscard())return;
      const draft=templateSceneDraft(template,this.scenes,setup);
      this.open(draft);this.dirty=true;
      this.status(this.tr("Template opened as a new draft. Review settings and save to add it to your scenes."));
      this.setSaveFeedback({text:this.tr("Template draft. Review missing sources and widget settings before saving."),error:false,slot:0});
      this.render();
    },true);
    create.disabled=this.busy||!this.revision||this.scenes.length>=100;
    updateSummary();footer.append(create,summary);form.append(footer);panel.append(form);
    return panel;
  }
  render(){
    if(this.view!=="scenes"||!this.content)return;
    this.cancelReorder();this.content.replaceChildren();this.entitySelector=null;this.autoUnitOption=null;this.canvases=null;
    this.saveNotice=null;this.saveButton=null;this.orbButtons=[];this.settingsPanel=null;
    this.content.inert=this.busy;this.content.setAttribute("aria-busy",String(this.busy));
    const {panel:scenePanel,actions:sceneActions}=this.editorPanel(this.tr("Scene"));
    const bar=el("div",undefined,"scene-fields");scenePanel.append(bar);this.content.append(scenePanel);

    const choices=[["",this.draft?.id===null?this.tr("New scene"):this.tr("Select a scene…")],...this.scenes.map(s=>[s.id,s.name])];
    this.field(bar,this.tr("Scene"),this.selectControl(choices,this.draft?.id??"",v=>{
      if(v===(this.draft?.id??""))return;
      if(!this.busy&&this.allowDiscard()){
        this.open(this.scenes.find(s=>s.id===v)||null);
        this.status(this.draft?this.tr("Edit a scene, then save. Changes in this preview are not sent to the orbs."):this.tr("Select a scene or create a new one."));
      }
      this.render();
    }));
    if(this.draft)this.field(bar,this.tr("Scene name"),this.input(this.draft.name,v=>{this.draft.name=v;this.change();},"text",{maxLength:40,placeholder:this.tr("e.g. Office")}),this.tr("Name of the entire five-orb layout."));
    const newScene=this.button(this.tr("New scene"),()=>{if(this.busy||!this.revision||!this.allowDiscard())return;this.open({id:null,name:"",slots:Object.fromEntries([1,2,3,4,5].map(i=>[i,fresh()]))});this.dirty=true;this.render();});
    newScene.disabled=this.busy||!this.revision||this.scenes.length>=100;
    const duplicate=this.button(this.tr("Duplicate scene"),()=>{if(this.busy||!this.draft)return;if(this.draft.id===this.sceneSelectedId)this.sceneSelectedSlot=this.selectedSlot;this.draft=clone(this.draft);this.draft.id=null;this.draft.name=(this.draft.name+" copy").slice(0,40);this.dirty=true;this.setSaveFeedback(null);this.status(this.tr("Unsaved scene changes."));this.render();});
    duplicate.disabled=this.busy||!this.draft||this.scenes.length>=100;
    const templates=this.button(this.tr("Scene templates"),()=>{
      if(this.busy||!this.revision||this.scenes.length>=100)return;
      this.templateSetup=this.templateSetup?null:newTemplateSetup();this.render();
    });
    templates.disabled=this.busy||!this.revision||this.scenes.length>=100;
    templates.setAttribute("aria-expanded",String(!!this.templateSetup));
    sceneActions.append(newScene,templates,duplicate);
    const remove=this.button(this.tr("Delete scene"),()=>this.deleteScene());remove.className="danger";
    remove.disabled=this.busy||!this.draft?.id||this.scenes.length<=1;
    if(this.scenes.length<=1)remove.title=this.tr("At least one scene must remain.");
    else if(!this.draft?.id)remove.title=this.tr("Select a saved scene to delete.");
    const exportButton=this.button(this.tr("Export scene"),()=>this.exportScene());
    exportButton.disabled=this.busy||!this.scenes.some(s=>s.id===this.draft?.id);
    exportButton.title=this.tr("Download the saved scene (unsaved edits are not included).");
    const file=el("input");file.type="file";file.accept=".json,application/json";file.hidden=true;
    file.addEventListener("change",()=>{const selected=file.files?.[0];file.value="";if(selected)this.importScene(selected);});
    const importButton=this.button(this.tr("Import scene"),()=>{if(!this.busy)file.click();});
    importButton.disabled=this.busy||!this.revision||this.scenes.length>=100;
    importButton.title=this.tr("Open a JSON scene as a new draft; nothing is saved automatically.");
    sceneActions.append(exportButton,importButton,remove,file);
    if(this.templateSetup)this.content.append(this.renderTemplateLibrary());
    if(!this.draft){
      const footer=this.editorActions(this.tr("Save scene"),()=>this.save(),()=>{if(!this.busy)this.load(this.sceneSelectedId,this.sceneSelectedSlot);});
      this.saveNotice=footer.notice;this.saveButton=footer.saveButton;this.saveButton.disabled=true;footer.reloadButton.disabled=this.busy;
      this.content.append(footer.element);this.syncSaveFeedback();
      return;
    }
    const {panel:preview,actions:previewActions}=this.editorPanel(this.tr("Live preview"));
    const grid=el("div",undefined,"orbs");this.canvases=[];this.orbButtons=[];
    const reorderable=independentSlots(this.draft.slots),targets=[],handles=[];
    this.orbMoveButtons=[];
    if(reorderable){
      previewActions.classList.add("scene-move");
      for(const [text,delta] of [["←",-1],["→",1]]){
        const button=this.button(text,()=>{
          if(this.swapOrbs(this.selectedSlot,this.selectedSlot+delta)){
            const preferred=this.orbMoveButtons[delta<0?0:1];
            (preferred.disabled?this.orbMoveButtons[delta<0?1:0]:preferred).focus();
          }
        });
        const label=delta<0?this.tr("Move selected orb left"):this.tr("Move selected orb right");
        button.title=label;button.setAttribute("aria-label",label);
        button.disabled=this.selectedSlot+delta<1||this.selectedSlot+delta>5;
        this.orbMoveButtons.push(button);previewActions.append(button);
      }
    }
    for(let i=1;i<=5;i++){
      const target=el("div",undefined,"orb-slot"),b=this.button("",()=>{this.selectedSlot=i;this.render();});
      b.className="orb"+(i===this.selectedSlot?" active":"");
      const c=el("canvas");c.width=240;c.height=240;c.setAttribute("aria-label",this.tr("Orb {number}",{number:i}));
      b.setAttribute("aria-pressed",String(i===this.selectedSlot));
      b.append(c,el("span",this.tr("Orb {number}",{number:i})),el("span",this.tr(KIND_NAMES[this.draft.slots[String(i)].kind]),"orb-meta"));target.append(b);
      if(reorderable){const handle=reorderHandle(this.tr("Drag orb {number} to swap",{number:i}));handles.push(handle);target.append(handle);}
      grid.append(target);targets.push(target);this.canvases.push(c);this.orbButtons.push(b);
    }
    if(handles.length){
      const draft=this.draft;
      this.reorderGesture=new PointerReorder(targets,()=>this.view==="scenes"&&!this.busy&&this.draft===draft&&independentSlots(draft.slots),(from,to)=>this.swapOrbs(from+1,to+1));
      handles.forEach((handle,index)=>this.reorderGesture.bind(handle,index));
    }
    this.historyHint=el("p","","hint");
    preview.append(grid,el("p",reorderable?this.tr("Drag a grip onto another orb to swap their settings, or move the selected orb with the arrows."):this.tr("Multi-Orb widgets use all five displays and cannot be reordered."),"helper"),this.historyHint);this.content.append(preview);
    const {panel:form}=this.editorPanel(this.tr("Orb {number} settings",{number:this.selectedSlot}));this.settingsPanel=form;
    const fields=el("div",undefined,"fields");form.append(fields);this.content.append(form);
    const s=this.draft.slots[String(this.selectedSlot)];
    this.field(fields,this.tr("Widget type"),this.widgetTypeControl(s.kind,v=>{
      if(MULTI_ORB_KINDS.includes(v)&&!MULTI_ORB_KINDS.includes(s.kind)&&!window.confirm(this.tr("Use all five orbs for this Multi-Orb widget? This replaces the other widget settings in the draft."))){this.render();return;}
      if(MULTI_ORB_KINDS.includes(s.kind)&&!MULTI_ORB_KINDS.includes(v)){
        if(!window.confirm(this.tr("Return to independent widgets? The other four orbs will be reset to Disabled in this draft."))){this.render();return;}
        for(let i=1;i<=5;i++)if(i!==this.selectedSlot)this.draft.slots[String(i)]=fresh();
      }
      if(["span_text","text"].includes(s.kind)&&!["span_text","text"].includes(v))s.label=s.label.slice(0,10);
      if(v==="countdown"&&s.kind!=="countdown"){s.countdown_source="timer";s.countdown_target="";s.countdown_unit="seconds";if(!s.entity_id.startsWith("timer."))s.entity_id="";}
      if(v!=="countdown"){delete s.countdown_source;delete s.countdown_target;delete s.countdown_unit;}
      for(const key of new Set(Object.values(TEXT_KEYS).flat()))if(!(TEXT_KEYS[v]||[]).includes(key))delete s[key];
      s.kind=v;if(["weather","calendar"].includes(v)&&!s.entity_id.startsWith(v+"."))s.entity_id="";
      this.numericOnly.delete(this.selectedSlot);this.change();this.render();
    }),this.tr("Choose how this orb displays data."),true);
    if(s.kind==="span_value")fields.append(el("p",this.tr("One digit or punctuation glyph per orb, right aligned. Precision is reduced to fit; overflow shows OVFL. No unit."),"helper full"));
    if(s.kind==="span_graph")fields.append(el("p",this.tr("One history curve across five orbs, shared scale and color. The middle shows the current value and unit."),"helper full"));
    if(s.kind==="span_progress")fields.append(el("p",this.tr("All five orbs share this source and color. The center shows the normalized percentage (Minimum = 0%, Maximum = 100%)."),"helper full"));
    // Capabilities are device-specific; the shared draft is not tied to hardware.
    if(s.kind==="disabled"){
      this.field(fields,this.tr("Empty display"),this.selectControl([["no_data",this.tr("NO DATA")],["blank",this.tr("Black screen")],["disabled",this.tr("DISABLED")],["custom",this.tr("Custom text")]],s.empty_mode||"no_data",v=>{s.empty_mode=v;this.change();this.render();}),this.tr("Only applies to this disabled slot in this scene. Black is software blanking, not a backlight power-off."),true);
      if(s.empty_mode==="custom")this.field(fields,this.tr("Empty display text"),this.input(s.empty_text||"",v=>{s.empty_text=v;this.change();},"text",{maxLength:8}),this.tr("Up to eight display glyphs."),true);
    }else if(s.kind==="text"){
      this.entityField(fields,s);
      if(!s.entity_id)this.field(fields,this.tr("Static text"),this.input(s.label,v=>{s.label=v;this.change();},"text",{maxLength:32,placeholder:"DRUCK FERTIG"}),this.tr("Up to 32 characters. Automatically wraps and scales to fit this orb. Leave the source entity empty for static text."),true);
      else fields.append(el("p",this.tr("Displays up to 32 glyphs of the entity state. Long text is truncated with an ellipsis. Clear the entity to use static text."),"helper full"));
      this.field(fields,this.tr("Text color"),this.colorControl(s.color,v=>{s.color=v;this.change();}),this.tr("Color of the text."));
      this.field(fields,this.tr("Text alignment"),this.selectControl(this.localChoices(TEXT_ALIGNMENTS),s.text_alignment||"center",v=>{s.text_alignment=v;this.change();}));
      this.field(fields,this.tr("Text size"),this.selectControl(this.localChoices(TEXT_SIZES),s.text_size||"auto",v=>{s.text_size=v;this.change();}),this.tr("Auto fits the largest text. Medium and Small cap glyph height at about 42 and 28 pixels; text still shrinks to fit."));
      this.field(fields,this.tr("Line limit"),this.selectControl(this.localChoices(TEXT_LINES),s.text_max_lines||"4",v=>{s.text_max_lines=v;this.change();}),this.tr("Text scales down to fit within the selected number of lines."));
      fields.append(el("span",this.tr("Custom text layout requires updated OrbDeck firmware. Older firmware uses automatic centered text."),"helper full"));
    }else if(s.kind==="span_text"){
      this.entityField(fields,s);
      if(!s.entity_id)this.field(fields,this.tr("Static text"),this.input(s.label,v=>{s.label=v;this.change();},"text",{maxLength:32,placeholder:"DRUCK FERTIG"}),this.tr("Up to 32 characters. Leave the source entity empty for static text."),true);
      else fields.append(el("p",this.tr("Up to 32 supported glyphs of the entity state are displayed. Clear the entity to use static text."),"helper full"));
      this.field(fields,this.tr("Accent color"),this.colorControl(s.color,v=>{s.color=v;this.change();}),this.tr("Shared color for all five orbs."));
      this.field(fields,this.tr("Text alignment"),this.selectControl(this.localChoices(TEXT_ALIGNMENTS),s.text_alignment||"center",v=>{s.text_alignment=v;this.change();}),this.tr("Applies to static text."));
      this.field(fields,this.tr("Scroll mode"),this.selectControl(this.localChoices(MARQUEE_MODES),s.marquee_mode||"auto",v=>{s.marquee_mode=v;this.change();this.render();}));
      if(s.marquee_mode!=="off")this.field(fields,this.tr("Scroll speed"),this.selectControl(this.localChoices(MARQUEE_SPEEDS),s.marquee_speed||"normal",v=>{s.marquee_speed=v;this.change();}),this.tr("Custom speed and scrolling short text require updated firmware."));
      else fields.append(el("span",this.tr("When scrolling is off, only the first five display glyphs are shown."),"helper full"));
    }else if(s.kind==="calendar"){
      this.entityField(fields,s);
      this.field(fields,this.tr("Calendar view"),this.selectControl([["next",this.tr("Next event")],["countdown",this.tr("Countdown")],["agenda",this.tr("Agenda")],["count",this.tr("Event count")]],s.calendar_view||"next",v=>{s.calendar_view=v;this.change();this.render();}));
      if(["agenda","count"].includes(s.calendar_view))this.field(fields,this.tr("Calendar period"),this.selectControl([["today",this.tr("Today")],["tomorrow",this.tr("Tomorrow")],["week",this.tr("Next 7 days")]],s.calendar_period||"today",v=>{s.calendar_period=v;this.change();}),this.tr("Agenda shows up to two ongoing/upcoming events. Count includes the entire period."));
      if(s.calendar_view!=="count")this.field(fields,this.tr("Custom title (optional)"),this.input(s.label,v=>{s.label=v;this.change();},"text",{maxLength:10,placeholder:this.tr("Use event title automatically")}),this.tr("Leave blank to show the event title. Long event titles end with an ellipsis. A custom title replaces the event title (max. 10 glyphs)."));
      this.field(fields,this.tr("Accent color"),this.colorControl(s.color,v=>{s.color=v;this.change();}),this.tr("Color of the event label."));
    }else if(s.kind==="countdown"){
      this.field(fields,this.tr("Countdown source"),this.selectControl(this.localChoices(COUNTDOWN_SOURCES),s.countdown_source||"timer",v=>{
        s.countdown_source=v;if(v==="target"||(v==="timer"&&!s.entity_id.startsWith("timer.")))s.entity_id="";
        if(v!=="target")s.countdown_target="";if(v!=="duration")s.countdown_unit="seconds";
        this.change();this.render();
      }));
      if(s.countdown_source==="target"){
        this.countdownTargetField(fields,s);
      }else{
        this.entityField(fields,s);
        if(s.countdown_source==="duration")this.field(fields,this.tr("Source time unit"),this.selectControl(this.localChoices(COUNTDOWN_UNITS),s.countdown_unit||"seconds",v=>{s.countdown_unit=v;this.change();}),this.tr("The entity supplies the remaining duration. Its own updates determine the display."));
        else if(s.countdown_source==="timestamp")fields.append(el("p",this.tr("The entity state must contain an ISO date/time."),"helper full"));
      }
      this.field(fields,this.tr("Display label (optional)"),this.input(s.label,v=>{s.label=v;this.change();},"text",{maxLength:10,placeholder:"COUNTDOWN"}),this.tr("Leave blank for the entity name or COUNTDOWN."));
      this.field(fields,this.tr("Accent color"),this.colorControl(s.color,v=>{s.color=v;this.change();}));
      fields.append(el("p",this.tr("Shows hours:minutes:seconds, or days and hours for long durations. Expired targets show DONE; inactive HA timers show IDLE."),"helper full"));
    }else if(s.kind==="analog"){
      const zones=typeof Intl.supportedValuesOf==="function"?Intl.supportedValuesOf("timeZone"):["Europe/Berlin","Europe/London","America/New_York","Asia/Tokyo","Asia/Kolkata","Asia/Kathmandu"];
      const zoneList=[...new Set(["UTC",...zones,...(s.clock_timezone&&s.clock_timezone!=="local"?[s.clock_timezone]:[])])].sort();
      this.field(fields,this.tr("Time zone"),this.selectControl([["local",this.tr("Home Assistant local time")],...zoneList.map(z=>[z,z])],s.clock_timezone||"local",v=>{s.clock_timezone=v;this.change();}),this.tr("Uses IANA time zones, including automatic daylight-saving time."));
      this.field(fields,this.tr("Display label (optional)"),this.input(s.label,v=>{s.label=v;this.change();},"text",{maxLength:10,placeholder:"BERLIN"}),this.tr("Up to ten glyphs."));
      this.field(fields,this.tr("Clock color"),this.colorControl(s.color,v=>{s.color=v;this.change();}),this.tr("Dial and hour/minute hands. Seconds hand is red."));
      const check=el("label",undefined,"check-row");check.append(this.input(s.clock_seconds!==false,v=>{s.clock_seconds=v;this.change();},"checkbox"),el("span",this.tr("Show seconds hand")));fields.append(check);
    }else if(s.kind==="date"){
      this.field(fields,this.tr("Date view"),this.selectControl([["full",this.tr("Full date")],["month",this.tr("Month overview")]],s.date_view||"full",v=>{s.date_view=v;this.change();this.render();}));
      this.field(fields,this.tr("Weekday language"),this.selectControl(this.localChoices(DATE_LANGUAGES),s.date_language||"auto",v=>{s.date_language=v;this.change();}),this.tr("Uses Home Assistant local date; no entity required."));
      this.field(fields,this.tr("Accent color"),this.colorControl(s.color,v=>{s.color=v;this.change();}),this.tr("Color of the weekday label."));
    }else{
      this.entityField(fields,s);
      if(s.kind==="weather")this.field(fields,this.tr("Weather period"),this.selectControl(this.localChoices(WEATHER_PERIODS),s.weather_period||"current",v=>{s.weather_period=v;this.change();this.render();}),this.tr("Daily forecast temperature, if the selected weather entity supports it."));
      if(s.kind!=="span_value")this.field(fields,s.kind==="large"?this.tr("Fallback label"):this.tr("Display label"),this.input(s.label,v=>{s.label=v;this.change();},"text",{maxLength:10,placeholder:s.kind==="weather"?(s.weather_period&&s.weather_period!=="current"?this.tr("Auto from forecast day"):this.tr("Auto from weather condition")):this.tr("Auto from entity name")}),s.kind==="large"?this.tr("Shown only when stale or on older firmware."):this.tr("Text above the value (max. 10 glyphs). Leave blank to use the entity name, weather condition or forecast day."));
      if(!MULTI_ORB_KINDS.includes(s.kind)||s.kind==="span_graph")this.unitField(fields,s);
      if(s.kind==="sensor")this.symbolField(fields,s);
      this.field(fields,this.tr("Base accent color"),this.colorControl(s.color,v=>{s.color=v;this.change();}),this.tr("Used when no color or status rule matches."));
      if(s.kind!=="status"&&s.kind!=="span_progress")this.decimalField(fields,s);
      if(["gauge","progress","graph","span_progress","span_graph"].includes(s.kind))for(const [key,title] of [["minimum",this.tr("Minimum")],["maximum",this.tr("Maximum")]])this.field(fields,title,this.input(s[key],v=>{s[key]=v;this.change();},"number",{step:"any"}));
      if(["graph","span_graph"].includes(s.kind)){
        const scale=el("div",undefined,"field");scale.append(el("span",this.tr("Graph scaling")));
        const check=el("label",undefined,"check-row scale-row");
        check.append(this.input(s.graph_auto_scale,v=>{s.graph_auto_scale=v;this.change();},"checkbox"),el("span",this.tr("Auto scale")));
        scale.append(check,el("span",this.tr("Automatically fit the observed range. Turn off to use Minimum and Maximum."),"helper"));fields.append(scale);
        this.field(fields,this.tr("Recorder window (min)"),this.selectControl(PERIODS.map(p=>[p,p]),s.graph_minutes,v=>{s.graph_minutes=Number(v);this.change();}),this.tr("History used for the graph preview and the device."));
      }
      const status=s.kind==="status", rules=status?s.status_rules:s.threshold_rules;
      form.append(el("h3",status?this.tr("Status mappings"):this.tr("Color thresholds"),"subheading"),el("p",status?this.tr("Match an exact HA state and optionally replace its displayed text."):this.tr("Choose a color when the raw sensor value reaches a threshold. The highest matching threshold wins."),"helper"));
      rules.forEach((rule,i)=>{const row=el("div",undefined,"rule"+(status?" status-rule":""));this.field(row,status?this.tr("HA state"):this.tr("From value"),this.input(status?rule.state:rule.threshold,v=>{rule[status?"state":"threshold"]=v;this.change();},status?"text":"number",status?{maxLength:64}:{step:"any"}));if(status)this.field(row,this.tr("Display text"),this.input(rule.text,v=>{rule.text=v;this.change();},"text",{maxLength:8}));this.field(row,this.tr("Color"),this.colorControl(rule.color,v=>{rule.color=v;this.change();}));row.append(this.button(this.tr("Remove"),()=>{rules.splice(i,1);this.change();this.render();}));form.append(row);});
      const add=this.button(this.tr("Add rule"),()=>{rules.push(status?{state:"",text:"",color:"amber"}:{threshold:0,color:"amber"});this.change();this.render();});add.disabled=rules.length>=10;form.append(add);
    }
    const footer=this.editorActions(this.tr("Save scene"),()=>this.save(),()=>{if(!this.busy&&this.allowDiscard())this.load(this.sceneSelectedId,this.draft?.id===this.sceneSelectedId?this.selectedSlot:this.sceneSelectedSlot);});
    this.saveNotice=footer.notice;this.saveButton=footer.saveButton;this.saveButton.disabled=this.busy||!this.dirty;
    this.content.append(footer.element);this.syncSaveFeedback();this.redraw();
  }
  marqueeStep(s,state){
    const raw=s.entity_id?state?.state:s.label;
    const text=raw==null||(s.entity_id&&["unknown","unavailable"].includes(raw))?"":pixel(raw,32);
    const signature=JSON.stringify([text,s.marquee_mode||"auto",s.marquee_speed||"normal",s.color]);
    const now=Date.now();
    if(this.marqueeText!==signature){this.marqueeText=signature;this.marqueeStarted=now;}
    return scrollText(s,text)?Math.max(0,Math.floor((now-(this.marqueeStarted??now))/(MARQUEE_MS[s.marquee_speed]||500))):0;
  }
  redrawAnalog(){
    if(this.view!=="scenes"||!this.draft||!this.canvases||!this._hass)return;
    for(let i=1;i<=5;i++){const s=this.draft.slots[String(i)];if(s.kind==="analog")drawWidgetRaster(this.canvases[i-1].getContext("2d"),analogDisplay(s,this._hass.config?.time_zone),"analog");else if(s.kind==="countdown"&&s.countdown_source!=="duration")this.redrawCountdown(i,s);}
  }
  redrawCountdown(i,s,force=false){
    const value=countdownDisplay(s,this._hass.states?.[s.entity_id],this._hass.config?.time_zone);
    const signature=JSON.stringify(value);
    this.countdownPreviewSignatures??=new Map();
    if(force||this.countdownPreviewSignatures.get(i)!==signature){
      drawWidgetRaster(this.canvases[i-1].getContext("2d"),value,"sensor");this.countdownPreviewSignatures.set(i,signature);
    }
  }
  redrawMarquee(){
    if(!this.canvases||!this._hass)return;
    const s=this.draft.slots["1"],state=this._hass.states?.[s.entity_id];
    const step=this.marqueeStep(s,state);
    if(this.lastMarqueeStep===step)return;
    this.lastMarqueeStep=step;
    for(let i=1;i<=5;i++)drawWidgetRaster(this.canvases[i-1].getContext("2d"),multiOrbDisplay(s,state,i,step),"large");
  }
  redraw(){
    if(this.view!=="scenes"||!this.draft||!this.canvases||!this._hass)return;
    if(this.autoUnitOption){const s=this.draft.slots[String(this.selectedSlot)];this.autoUnitOption.textContent=this.tr("Auto from entity ({unit})",{unit:this._hass.states?.[s.entity_id]?.attributes?.[s.kind==="weather"?"temperature_unit":"unit_of_measurement"]||this.tr("no unit")});}
    if(this.started)this.previewHistory.update(this.draft.slots,this._hass.states||{},
      (entity_id,minutes)=>this.ws("history",{entity_id,minutes}),()=>{if(this.started)this.redraw();});
    if(this.started)this.weatherPreview.update(this.draft.slots,this._hass.states||{},entity_id=>this.ws("forecast",{entity_id}),()=>{if(this.started)this.redraw();});
    if(this.started)this.calendarPreview.update(this.draft.slots,this._hass.states||{},args=>this.ws("calendar",args),()=>{if(this.started)this.redraw();});
    this.mdiPreview??=new MdiPreview();
    if(this.started!==false)this.mdiPreview.update(this.draft.slots,name=>this.ws("mdi",{name}),()=>{if(this.started!==false&&this.view==="scenes"&&this.draft)this.redraw();});
    if(this.mdiHint?.node.isConnected)this.mdiHint.node.textContent=this.tr(this.mdiPreview.hint(this.mdiHint.slot));
    const sources=[];
    const marqueeSlot=this.draft.slots["1"];
    const marqueeStep=marqueeSlot?.kind==="span_text"?this.marqueeStep(marqueeSlot,this._hass.states?.[marqueeSlot.entity_id]):0;
    this.lastMarqueeStep=marqueeStep;
    for(let i=1;i<=5;i++){const s=this.draft.slots[String(i)],state=this.weatherPreview.state(s,this._hass.states?.[s.entity_id]);
      const samples=["graph","span_graph"].includes(s.kind)?this.previewHistory.values(s):[];
      if((s.kind==="graph"||(s.kind==="span_graph"&&i===3))&&displayNumber(state?.state)!==null)sources.push(this.tr("Orb {number}: {source}",{number:i,source:this.tr(this.previewHistory.source(s))}));
      if(s.kind==="analog")drawWidgetRaster(this.canvases[i-1].getContext("2d"),analogDisplay(s,this._hass.config?.time_zone),"analog");
      else if(s.kind==="countdown")this.redrawCountdown(i,s,true);
      else if(s.kind==="date")drawWidgetRaster(this.canvases[i-1].getContext("2d"),dateDisplay(s,this._hass.config?.time_zone,this._hass.config?.language),s.date_view==="month"?"month":"sensor");
      else if(s.kind==="calendar"){const v=this.calendarPreview.display(s,state,this._hass.config?.time_zone);drawWidgetRaster(this.canvases[i-1].getContext("2d"),v,v.kind||"sensor");}
      else if(["span_text","span_value"].includes(s.kind))drawWidgetRaster(this.canvases[i-1].getContext("2d"),multiOrbDisplay(s,state,i,marqueeStep),"large");
      else draw(this.canvases[i-1],s,state,samples,i,this.mdiPreview.mask(s));
    }
    if(this.historyHint)this.historyHint.textContent=this.tr("Firmware pixel layout · 100% brightness")+(sources.length?" · "+sources.join(" · "):"");
  }
  updateConditionHints(){
    for(const {step,hint,description} of this.rotationConditionHints||[]){
      const condition=step.condition,state=this._hass?.states?.[condition.entity_id];
      const available=state&&!["unknown","unavailable"].includes(state.state);
      const raw=available?(condition.attribute?state.attributes?.[condition.attribute]:state.state):undefined;
      const value=raw==null||typeof raw==="object"?this.tr("Not available"):typeof raw==="boolean"?(raw?this.tr("True"):this.tr("False")):String(raw);
      const text=condition.attribute?this.tr("Current attribute: {value}",{value}):this.tr("Current state: {value}",{value});
      if(hint&&hint.textContent!==text)hint.textContent=text;
      if(description)description.textContent=conditionSummary(condition,this._hass,this.tr.bind(this));
    }
  }
  rotationConditionEntity(value,onChange,isBusy,label=this.tr("Condition entity")){
    const host=el("div",undefined,"field");
    const update=next=>{
      if(!host.isConnected||isBusy()||next===value)return;
      value=next;onChange(next);
    };
    const mount=()=>{
      if(!host.isConnected)return;
      const picker=el("ha-selector");picker.hass=this._hass;picker.label=label;
      picker.value=value||undefined;picker.required=true;picker.disabled=isBusy();
      picker.selector={entity:{}};
      picker.addEventListener("value-changed",e=>{e.stopPropagation();update(typeof e.detail?.value==="string"?e.detail.value:"");});
      host.replaceChildren(picker);
    };
    const fallback=()=>{
      if(!host.isConnected)return;
      host.replaceChildren();
      this.field(host,this.tr("{label} ID",{label}),this.input(value,update,"text",{maxLength:255,disabled:isBusy(),placeholder:"sensor.power"}),this.tr("Native picker unavailable."));
    };
    if(customElements.get("ha-selector"))queueMicrotask(mount);
    else{host.textContent=this.tr("Loading entity selector…");ensureSelector().then(mount).catch(fallback);}
    return host;
  }
  rotationConditionEditor(step,index,expanded,changed,render,isBusy){
    const c=step.condition,numeric=conditionIsNumeric(c.operator),fields=el("div",undefined,"rotation-condition");
    const description=el("span",conditionSummary(c,this._hass,this.tr.bind(this)),"helper");
    const toggle=this.button("",()=>{if(expanded.has(step))expanded.delete(step);else expanded.add(step);render();});
    toggle.classList.add("condition-summary");toggle.setAttribute("aria-expanded",String(expanded.has(step)));
    const detailsLabel=el("div",undefined,"condition-description");
    detailsLabel.append(el("strong",numeric?this.tr("Numeric state"):this.tr("State")),description);
    toggle.append(detailsLabel,el("span",expanded.has(step)?"⌃":"⌄"));
    fields.append(toggle);
    const update=(patch,rerender=false)=>{Object.assign(step.condition,patch);changed();if(rerender)render();else this.updateConditionHints();};
    const hint=el("span","","helper condition-state");
    this.rotationConditionHints.push({step,hint,description});
    if(!expanded.has(step))return fields;
    const details=el("div",undefined,"condition-details");
    const types=el("div",undefined,"segments");types.setAttribute("role","group");types.setAttribute("aria-label",this.tr("Condition type"));
    for(const [type,label] of [["state",this.tr("State")],["numeric",this.tr("Numeric state")]]){
      const selected=(type==="numeric")===numeric;
      const button=this.button(label,()=>{
        if(selected||isBusy())return;
        const {entity_id,attribute}=step.condition;
        step.condition={entity_id,...(attribute?{attribute}:{}),...(type==="numeric"?{operator:"range",above:{value:null,inclusive:false}}:{operator:"eq",value:""})};
        changed();render();
      });
      button.setAttribute("aria-pressed",String(selected));types.append(button);
    }
    details.append(el("span",this.tr("Condition type"),"field"),types);
    const attributeChoices=()=>{
      const active=step.condition,attrs=this._hass?.states?.[active.entity_id]?.attributes||{};
      const names=Object.keys(attrs).filter(k=>["string","number","boolean"].includes(typeof attrs[k])).sort();
      if(active.attribute&&!names.includes(active.attribute))names.push(active.attribute);
      return [["",this.tr("Entity state")],...names.map(a=>[a,a])];
    };
    const attributeControl=this.selectControl(attributeChoices(),c.attribute||"",value=>{
      if(value)step.condition.attribute=value;else delete step.condition.attribute;
      changed();this.updateConditionHints();
    });
    details.append(this.rotationConditionEntity(c.entity_id,value=>{
      step.condition.entity_id=value;delete step.condition.attribute;
      attributeControl.replaceChildren(...attributeChoices().map(([v,label])=>{const option=el("option",label);option.value=v;return option;}));
      attributeControl.value="";changed();this.updateConditionHints();
    },isBusy));
    this.field(details,this.tr("Attribute (optional)"),attributeControl);
    if(numeric){
      const limits=el("div",undefined,"condition-limits");
      for(const [key,title,label] of [["above",this.tr("Lower limit"),this.tr("Above")],["below",this.tr("Upper limit"),this.tr("Below")]]){
        const bound=conditionRange(step.condition)[key],box=el("fieldset",undefined,"condition-limit");
        box.append(el("legend",title));
        const source=!bound?"none":Object.hasOwn(bound,"entity_id")?"entity":"number";
        const setBound=(next,rerender=false)=>{
          const range=conditionRange(step.condition);
          if(next)range[key]=next;else delete range[key];
          step.condition=range;changed();
          if(rerender)render();else this.updateConditionHints();
        };
        for(const [type,label] of [["none",this.tr("Not set")],["number",this.tr("Fixed number")],["entity",this.tr("Entity value")]]){
          const choice=el("label",undefined,"check-row condition-bound-choice"),radio=el("input");
          radio.type="radio";radio.name="step-"+index+"-"+key;radio.value=type;radio.checked=source===type;
          radio.addEventListener("change",()=>{
            if(!radio.checked||source===type||isBusy())return;
            const inclusive=conditionRange(step.condition)[key]?.inclusive||false;
            setBound(type==="none"?null:type==="entity"?{entity_id:"",inclusive}:{value:null,inclusive},true);
          });
          choice.append(radio,el("span",label));box.append(choice);
        }
        if(source==="number")this.field(box,label,this.input(bound.value,value=>{
          setBound({...conditionRange(step.condition)[key],value:Number.isFinite(value)?value:null});
        },"number",{step:"any",placeholder:"e.g. 1000"}));
        if(source==="entity")box.append(this.rotationConditionEntity(bound.entity_id,value=>{
          setBound({...conditionRange(step.condition)[key],entity_id:value});
        },isBusy,this.tr("{limit} entity",{limit:title})));
        if(bound){
          const inclusive=el("label",undefined,"check-row");inclusive.append(this.input(bound.inclusive,value=>{
            setBound({...conditionRange(step.condition)[key],inclusive:value});
          },"checkbox"),el("span",this.tr("Include equality")));box.append(inclusive);
        }
        limits.append(box);
      }
      details.append(limits);
    }else{
      this.field(details,this.tr("Comparison"),this.selectControl(this.localChoices(STATE_OPERATORS),c.operator,v=>update({operator:v})));
      this.field(details,this.tr("State"),this.input(c.value,v=>update({value:v}),"text",{maxLength:255,placeholder:this.tr("e.g. on")}));
    }
    const actions=el("div",undefined,"condition-actions");
    const remove=this.button(this.tr("Remove condition"),()=>{if(isBusy())return;expanded.delete(step);delete step.condition;changed();render();});
    remove.setAttribute("aria-label",this.tr("Remove condition from step {number}",{number:index+1}));
    actions.append(remove,this.button(this.tr("Done"),()=>{expanded.delete(step);render();}));
    details.append(hint,actions);fields.append(details);
    return fields;
  }
  async openRotationView(){
    const body=el("div",undefined,"rotation-page");this.content.append(body);
    let data=null,id=null,name="",steps=[],dirty=false,busy=false,feedback=null,footer=null,summary=null;
    let moveButtons=[],editing=false;const expanded=new Set();
    const setMessage=(value,error=false)=>{feedback={text:value,error};this.status(value,error);this.renderFeedback(footer?.notice,feedback);};
    const choose=key=>{
      const item=data?.rotations.find(r=>r.id===key);
      id=item?.id??null;this.rotationSelectedId=id;editing=!!item;name=item?.name??"";steps=clone(item?.steps||[]);expanded.clear();dirty=false;feedback=null;
    };
    const discard=()=>!dirty||window.confirm(this.tr("Discard unsaved rotation changes?"));
    this.rotationLeave=()=>!busy&&discard();
    const refresh=async preferred=>{
      busy=true;feedback=null;render();setMessage(this.tr("Loading rotations…"));
      try{
        const result=await this.ws("rotation/load");
        if(!body.isConnected)return;
        data=result;choose(preferred);
        this.status(this.tr("Create reusable scene playlists. Assign and start rotations in Devices or on the companion device page."));
      }catch(e){setMessage(e.message?this.errorText(e.message):this.tr("Unable to load rotations."),true);}
      finally{busy=false;if(body.isConnected)render();}
    };
    const usage=()=>data?.devices.filter(d=>id!==null&&d.rotation_id===id)||[];
    const summaryText=()=>{
      const count=steps.filter(s=>s.condition).length,total=steps.reduce((n,s)=>n+(Number.isFinite(s.duration)?s.duration:0),0);
      return count?this.tr("{steps} steps · up to {total} s per pass · {count} conditional",{steps:steps.length,total,count}):this.tr("{steps} steps · {total} s total",{steps:steps.length,total});
    };
    const changed=()=>{
      dirty=true;feedback=null;this.renderFeedback(footer?.notice,null);this.status(this.tr("Unsaved rotation changes."));
      if(footer)footer.saveButton.disabled=busy;
      if(summary)summary.textContent=summaryText();
    };
    const save=async()=>{
      if(busy||!dirty||!data)return;
      if(!name.trim()){setMessage(this.tr("Enter a rotation name."),true);return;}
      if(steps.some(s=>!Number.isInteger(s.duration)||s.duration<data.min_duration||s.duration>data.max_duration)){
        setMessage(this.tr("Enter a whole-number duration within the allowed range."),true);return;
      }
      const invalidCondition=steps.findIndex(s=>Object.hasOwn(s,"condition")&&!conditionValid(s.condition));
      if(invalidCondition>=0){setMessage(this.tr("Step {number}: choose a valid entity, state or numeric limit (lower limit must not exceed upper limit).",{number:invalidCondition+1}),true);return;}
      const previous=data.rotations.find(r=>r.id===id);
      if(previous&&usage().length&&JSON.stringify(previous.steps)!==JSON.stringify(steps)&&
         !window.confirm(this.tr("Save changed playlist? Previously enabled affected rotations restart with the new steps (if at least two remain). Disabled rotations stay off.")))return;
      busy=true;feedback=null;render();setMessage(this.tr("Saving rotation…"));
      try{
        data=await this.ws("rotation/save",{rotation_id:id,revision:data.revision,name,steps});
        choose(data.rotation_id);setMessage(this.tr("Rotation saved. Previously enabled devices restart with the new playlist when valid and available."));
      }catch(e){setMessage(e.message?this.errorText(e.message):this.tr("Save failed."),true);}
      finally{busy=false;if(body.isConnected)render();}
    };
    const remove=async()=>{
      if(busy||!id||usage().length||!window.confirm(this.tr("Delete this rotation?")+(dirty?this.tr(" Unsaved changes will be lost."):"")))return;
      busy=true;feedback=null;render();
      try{
        data=await this.ws("rotation/delete",{rotation_id:id,revision:data.revision});
        choose(null);setMessage(this.tr("Rotation deleted."));
      }catch(e){setMessage(e.message?this.errorText(e.message):this.tr("Delete failed."),true);}
      finally{busy=false;if(body.isConnected)render();}
    };
    const render=()=>{
      this.cancelReorder();body.replaceChildren();footer=null;summary=null;moveButtons=[];this.rotationConditionHints=[];
      body.inert=busy;body.setAttribute("aria-busy",String(busy));
      const selection=this.editorPanel(this.tr("Rotation"));body.append(selection.panel);
      if(data){
        const add=this.button(this.tr("New rotation"),()=>{if(!discard())return;const prior=this.rotationSelectedId;choose(null);this.rotationSelectedId=prior;editing=true;changed();render();});
        add.disabled=busy||data.rotations.length>=100;
        const copy=this.button(this.tr("Duplicate rotation"),()=>{
          const used=new Set(data.rotations.map(r=>r.name.toLowerCase()));
          const base=name.trim()||"Rotation";let n=1,next;
          do{const suffix=n===1?" copy":" copy "+n;next=base.slice(0,40-suffix.length)+suffix;n++;}while(used.has(next.toLowerCase()));
          name=next;id=null;editing=true;steps=clone(steps);expanded.clear();changed();render();
        });
        copy.disabled=busy||id===null||data.rotations.length>=100;
        const del=this.button(this.tr("Delete rotation"),remove);del.classList.add("danger");del.disabled=busy||id===null||usage().length>0;
        if(usage().length)del.title=this.tr("Unassign or reassign all devices on their HA device pages before deleting.");
        selection.actions.append(add,copy,del);
        const fields=el("div",undefined,"scene-fields");selection.panel.append(fields);
        const selector=this.selectControl([["",editing&&id===null?this.tr("New rotation"):this.tr("Select a rotation…")],...data.rotations.map(r=>[r.id,r.name])],id??"",v=>{
          if(!discard()){selector.value=id??"";return;}
          choose(v||null);this.status(this.tr("Create reusable scene playlists. Assign and start rotations in Devices or on the companion device page."));render();
        });
        this.field(fields,this.tr("Rotation"),selector);
        if(!editing){
          selection.panel.append(el("p",this.tr("Select a saved rotation or create a new one."),"helper"));
          footer=this.editorActions(this.tr("Save rotation"),save,()=>refresh(this.rotationSelectedId));
          footer.saveButton.disabled=true;footer.reloadButton.disabled=busy;
          body.append(footer.element);this.renderFeedback(footer.notice,feedback);
          if(busy)for(const control of body.querySelectorAll("input,select,button"))control.disabled=true;
          return;
        }
        this.field(fields,this.tr("Rotation name"),this.input(name,v=>{name=v;changed();},"text",{maxLength:40,placeholder:this.tr("e.g. Office")}),this.tr("Shared playlist name."));
        selection.panel.append(el("p",id===null?this.tr("New draft — save before assigning."):usage().length?this.tr("Assigned to {devices}",{devices:usage().map(d=>d.title).join(", ")}):this.tr("Not assigned to any device."),"helper"));
        const playlist=this.editorPanel(this.tr("Scene playlist"));
        const choices=[[data.clock_step,this.tr("Clock (base face)")],...data.scenes.map(s=>[s.id,s.name])];
        const addStep=this.button(this.tr("Add step"),()=>{steps.push({scene_id:data.clock_step,duration:30});changed();render();});
        addStep.disabled=busy||steps.length>=data.max_steps;playlist.actions.append(addStep);
        playlist.panel.append(el("p",this.tr("Add at least two steps to start a rotation. Drag a grip or use the arrows to reorder. Optional conditions are checked before each step."),"helper"));
        const targets=[],handles=[];
        steps.forEach((step,index)=>{
          const row=el("div",undefined,"rotation-row"),marker=el("div",undefined,"step-marker");
          marker.append(el("span",String(index+1),"step-number"));
          if(!busy&&steps.length>1){const handle=reorderHandle(this.tr("Drag step {number}",{number:index+1}));handles.push(handle);marker.append(handle);}
          row.append(marker);targets.push(row);
          this.field(row,this.tr("Scene"),this.selectControl(choices,step.scene_id,v=>{step.scene_id=v;changed();}));
          this.field(row,this.tr("Seconds"),this.input(step.duration,v=>{step.duration=v;changed();},"number",{min:data.min_duration,max:data.max_duration,step:1}));
          const controls=el("div",undefined,"step-actions");
          const buttons=[];moveButtons.push(buttons);
          for(const [text,delta] of [["↑",-1],["↓",1]]){
            const b=this.button(text,()=>{
              if(!busy&&moveRotationStep(steps,index,delta)){
                changed();render();
                const pair=moveButtons[index+delta],preferred=pair[delta<0?0:1];
                (preferred.disabled?pair[delta<0?1:0]:preferred).focus();
              }
            });
            b.setAttribute("aria-label",this.tr(delta<0?"Move step {number} up":"Move step {number} down",{number:index+1}));
            b.disabled=busy||index+delta<0||index+delta>=steps.length;controls.append(b);buttons.push(b);
          }
          if(!step.condition){
            const addCondition=this.button(this.tr("Add condition"),()=>{
              if(busy)return;
              step.condition={entity_id:"",operator:"eq",value:""};expanded.add(step);changed();render();
            });
            addCondition.setAttribute("aria-label",this.tr("Add condition to step {number}",{number:index+1}));controls.append(addCondition);
          }
          const removeStep=this.button(this.tr("Remove"),()=>{steps.splice(index,1);changed();render();});
          removeStep.setAttribute("aria-label",this.tr("Remove step {number}",{number:index+1}));controls.append(removeStep);
          row.append(controls);
          if(step.condition)row.append(this.rotationConditionEditor(step,index,expanded,changed,render,()=>busy));
          playlist.panel.append(row);
        });
        if(handles.length){
          this.reorderGesture=new PointerReorder(targets,()=>!busy&&body.isConnected,(from,to)=>{
            if(!busy&&body.isConnected&&reorderRotationStep(steps,from,to)){changed();render();}
          },this);
          handles.forEach((handle,index)=>this.reorderGesture.bind(handle,index));
        }
        this.updateConditionHints();
        if(steps.some(s=>s.condition))playlist.panel.append(el("p",this.tr("Non-matching or unavailable entities are skipped. The current step finishes its duration; if no step matches, the clock is shown and the playlist retries every 5 seconds."),"helper"));
        summary=el("p",summaryText(),"helper");playlist.panel.append(summary);body.append(playlist.panel);
        footer=this.editorActions(this.tr("Save rotation"),save,()=>{if(discard())refresh(this.rotationSelectedId);});
      }else{
        selection.panel.append(el("p",busy?this.tr("Loading rotations…"):this.tr("Unable to load rotations. Reload to try again."),"helper"));
        footer=this.editorActions(this.tr("Save rotation"),save,()=>refresh(id));
      }
      footer.saveButton.disabled=busy||!dirty||!data;footer.reloadButton.disabled=busy;
      body.append(footer.element);this.renderFeedback(footer.notice,feedback);
      if(busy)for(const control of body.querySelectorAll("input,select,button"))control.disabled=true;
    };
    this.localeViewBusy=()=>busy;this.localeViewRender=render;
    await refresh(this.rotationSelectedId);
  }
  async openSourcesView(){
    const body=el("div",undefined,"sources-page");this.content.append(body);
    let data=null,draft=null,dirty=false,busy=false,result=null,discovered=[],selected=null,headerText="",headersExpanded=false,footer=null,feedback=null,previewPanel=null;
    let expanded=new Set(),discoveryControls=[];
    const setMessage=(value,error=false)=>{
      feedback={text:value,error};this.status(value,error);this.renderFeedback(footer?.notice,feedback);
    };
    const freshField=()=>({name:"",type:"number",path:"",unit:""});
    const newDraft=()=>({name:"",url:"",format:"json",interval:300,headers_mode:"keep",fields:[{...freshField(),name:"Value"}]});
    const choose=id=>{
      const item=data?.sources.find(s=>s.id===id);
      selected=item?.id??null;this.sourceSelectedId=selected;
      draft=item?{name:item.name,url:item.url,format:item.format,interval:item.interval,headers_mode:"keep",
        fields:item.fields.map(({id,name,type,path,unit})=>({id,name,type,path,unit}))}:null;
      result=null;discovered=[];headerText="";headersExpanded=false;dirty=false;feedback=null;
      expanded=new Set();
    };
    const discard=()=>!dirty||window.confirm(this.tr("Discard unsaved API source changes?"));
    this.sourcesLeave=()=>!busy&&discard();
    const changed=(requestChanged=false)=>{
      dirty=true;result=null;feedback=null;
      if(previewPanel)previewPanel.hidden=true;
      if(requestChanged){discovered=[];for(const control of discoveryControls)control.disabled=true;}
      this.renderFeedback(footer?.notice,null);this.status(this.tr("Unsaved API source changes. Test again to refresh the response preview."));
      if(footer)footer.saveButton.disabled=busy;
    };
    const payload=()=>{
      const out=clone(draft);
      if(out.headers_mode==="replace"){
        let headers;
        try{headers=JSON.parse(headerText||"{}");}catch{throw Error(this.tr("Enter HTTP headers as a JSON object."));}
        if(!headers||typeof headers!=="object"||Array.isArray(headers))throw Error(this.tr("Enter HTTP headers as a JSON object."));
        out.headers=headers;
      }
      return out;
    };
    const load=async preferred=>{
      busy=true;feedback=null;render();setMessage(this.tr("Loading sources…"));
      try{
        const snapshot=await this.ws("sources/load");
        if(!body.isConnected)return;
        data=snapshot;choose(preferred);
        this.status(this.tr("Create a source, test its response, then save. Use the resulting sensors in any compatible widget."));
      }catch(e){setMessage(e.message?this.errorText(e.message):this.tr("Unable to load sources."),true);}
      finally{busy=false;if(body.isConnected)render();}
    };
    const test=async()=>{
      if(busy||!draft)return;
      let source;
      try{source=payload();}catch(e){setMessage(this.errorText(e.message),true);return;}
      busy=true;result=null;feedback=null;render();setMessage(this.tr("Testing API response…"));
      try{
        result=await this.ws("sources/test",{source_id:selected,source});
        discovered=result.paths||[];
        const missing=(result.values||[]).filter(v=>v.value==null).length;
        setMessage(result.status==="OK"?(missing?this.tr("API responded; {count} configured field(s) unavailable.",{count:missing}):this.tr("API test successful.")):result.status,result.status!=="OK"||missing>0);
      }catch(e){discovered=[];setMessage(e.message?this.errorText(e.message):this.tr("Request failed."),true);}
      finally{busy=false;if(body.isConnected)render();}
    };
    const save=async()=>{
      if(busy||!dirty||!draft||!data)return;
      let source;
      try{source=payload();}catch(e){setMessage(this.errorText(e.message),true);return;}
      busy=true;feedback=null;render();setMessage(this.tr("Saving API source…"));
      try{
        data=await this.ws("sources/save",{source_id:selected,revision:data.revision,source});
        choose(selected||data.sources.find(s=>s.name===source.name.trim())?.id||null);
        setMessage(this.tr("Source saved. Reload to refresh the sensor status and entity IDs."));
      }catch(e){setMessage(e.message?this.errorText(e.message):this.tr("Save failed."),true);}
      finally{busy=false;if(body.isConnected)render();}
    };
    const remove=async()=>{
      if(busy||!selected||!window.confirm(this.tr("Delete this API source and its sensors? Widgets using those sensors will have no data.")+(dirty?this.tr(" Unsaved changes will be lost."):"")))return;
      busy=true;feedback=null;render();setMessage(this.tr("Deleting API source…"));
      try{
        data=await this.ws("sources/delete",{source_id:selected,revision:data.revision});
        choose(null);setMessage(this.tr("Source deleted."));
      }catch(e){setMessage(e.message?this.errorText(e.message):this.tr("Delete failed."),true);}
      finally{busy=false;if(body.isConnected)render();}
    };
    const duplicate=()=>{
      if(busy||!draft||!data||data.sources.length>=16)return;
      draft=duplicateApiSource(draft,data.sources.map(s=>s.name));
      selected=null;headerText="";headersExpanded=false;result=null;discovered=[];expanded=new Set();changed(true);
      this.status(this.tr("Unsaved duplicate. HTTP headers were not copied."));render();
    };
    const render=()=>{
      body.replaceChildren();footer=null;previewPanel=null;discoveryControls=[];
      body.inert=busy;body.setAttribute("aria-busy",String(busy));
      const renderFooter=()=>{
        footer=this.editorActions(this.tr("Save source"),save,()=>{if(discard())load(this.sourceSelectedId);});
        footer.saveButton.disabled=busy||!dirty||!draft;footer.reloadButton.disabled=busy;
        const testButton=this.button(this.tr("Test API"),test);testButton.disabled=busy||!draft;footer.extra.append(testButton);
        body.append(footer.element);this.renderFeedback(footer.notice,feedback);
        if(busy)for(const control of body.querySelectorAll("input,select,textarea,button"))control.disabled=true;
      };
      const library=this.editorPanel(this.tr("Data source"));body.append(library.panel);
      if(data){
        const addSource=this.button(this.tr("New source"),()=>{
          if(busy||!discard())return;
          const prior=this.sourceSelectedId;choose(null);this.sourceSelectedId=prior;
          draft=newDraft();expanded=new Set(draft.fields);changed();render();
        });
        addSource.disabled=busy||data.sources.length>=16;
        const copySource=this.button(this.tr("Duplicate source"),duplicate);copySource.disabled=busy||!selected||data.sources.length>=16;
        const deleteSource=this.button(this.tr("Delete source"),remove);deleteSource.disabled=busy||!selected;deleteSource.classList.add("danger");
        library.actions.append(addSource,copySource,deleteSource);
        const bar=el("div",undefined,"scene-fields");library.panel.append(bar);
        const selector=this.selectControl([["",draft&&selected===null?this.tr("New source"):this.tr("Select a data source…")],...data.sources.map(s=>[s.id,s.name])],selected??"",v=>{
          if(!discard()){selector.value=selected??"";return;}
          choose(v||null);this.status(this.tr("Edit source settings and test before saving."));render();
        });
        this.field(bar,this.tr("Data source"),selector);
        if(!draft){
          library.panel.append(el("p",this.tr("Select a saved data source or create a new one."),"helper"));
          renderFooter();return;
        }
        this.field(bar,this.tr("Source name"),this.input(draft.name,v=>{draft.name=v;changed();},"text",{maxLength:60}),this.tr("Name used as the sensor prefix."));
        const saved=data.sources.find(s=>s.id===selected);
        const connection=this.editorPanel(this.tr("Connection settings"));
        const state=el("div",undefined,"source-status");
        state.append(el("span",this.tr("Last saved source update:")),el("span",saved?.status||this.tr("Not saved"),saved?.status==="OK"?"ok":""));
        connection.actions.append(state);
        const fields=el("div",undefined,"fields");connection.panel.append(fields);body.append(connection.panel);
        const input=(key,title,help="",type="text",attrs={})=>this.field(fields,title,this.input(draft[key],v=>{draft[key]=v;changed(key==="url");},type,attrs),help,key==="url");
        input("url",this.tr("API URL"),this.tr("Public HTTP(S), standard ports, no redirects. Use header authentication, never credentials in the URL."),"url",{maxLength:2048,placeholder:"https://api.example.com/data"});
        this.field(fields,this.tr("Response format"),this.selectControl([["json","JSON"],["text",this.tr("Plain text")]],draft.format,v=>{
          draft.format=v;if(v==="text")for(const field of draft.fields)field.path="";changed(true);render();
        }));
        input("interval",this.tr("Refresh interval (seconds)"),this.tr("60–86400 seconds; one request for all fields."),"number",{min:60,max:86400,step:1});
        const advanced=el("details",undefined,"source-advanced");
        advanced.open=headersExpanded||draft.headers_mode==="replace";
        advanced.append(el("summary",this.tr("HTTP headers")+" · "+(draft.headers_mode==="replace"?this.tr("Replacement"):draft.headers_mode==="clear"?this.tr("Clear on save"):saved?.needs_headers?this.tr("Headers required"):saved?.has_headers?this.tr("Saved headers"):this.tr("None"))));
        advanced.addEventListener("toggle",()=>{if(advanced.isConnected)headersExpanded=advanced.open;});
        const headerFields=el("div",undefined,"fields");advanced.append(headerFields);connection.panel.append(advanced);
        this.field(headerFields,this.tr("HTTP headers"),this.selectControl([["keep",saved?.needs_headers?this.tr("Keep waiting for headers"):saved?.has_headers?this.tr("Keep saved headers"):this.tr("No headers")],["replace",this.tr("Replace / add headers")],["clear",this.tr("Clear headers")]],draft.headers_mode,v=>{
          draft.headers_mode=v;headerText="";headersExpanded=true;changed(true);render();
        }),this.tr("HTTPS only. Header values are stored on the HA server and never loaded back into this editor."),true);
        if(draft.headers_mode==="replace"){
          const headers=el("textarea");headers.className="source-headers";headers.value=headerText;headers.placeholder='{"Authorization":"Bearer YOUR_TOKEN"}';headers.autocomplete="off";headers.spellcheck=false;
          headers.addEventListener("input",()=>{headerText=headers.value;changed(true);});
          this.field(headerFields,this.tr("Headers (JSON)"),headers,this.tr("Write-only. Do not select sensitive response fields as sensors."),true);
        }
        const sensors=this.editorPanel(this.tr("Sensor fields"));
        const add=this.button(this.tr("Add field"),()=>{const field=freshField();draft.fields.push(field);expanded.add(field);changed();render();});
        add.disabled=busy||draft.fields.length>=16;sensors.actions.append(add);
        sensors.panel.append(el("p",this.tr("One HA sensor per field. For JSON, use dot-separated keys and [index] for arrays; leave the path empty for a scalar root or plain text."),"helper"));
        draft.fields.forEach((field,index)=>{
          const card=el("div",undefined,"source-field"),head=el("div",undefined,"source-field-header"),title=el("div",undefined,"source-field-title");
          const name=el("strong",field.name||this.tr("Field {number}",{number:index+1})),path=el("span",field.path||this.tr("(root value)"),"helper");title.append(name,path);
          head.append(title);
          const actual=saved?.fields.find(f=>f.id===field.id);
          if(actual){
            const value=actual.value==null?this.tr("Unavailable"):this.displayValue(actual.value)+(actual.unit?" "+actual.unit:"");
            const state=el("div",undefined,"source-field-state");state.append(el("div",value),el("div",this.tr("Saved sensor value"),"helper"));head.append(state);
          }
          const isOpen=expanded.has(field),edit=this.button(isOpen?this.tr("Collapse"):this.tr("Edit"),()=>{
            if(expanded.has(field))expanded.delete(field);else expanded.add(field);render();
          });
          edit.setAttribute("aria-expanded",String(isOpen));edit.setAttribute("aria-label",this.tr(isOpen?"Collapse {field}":"Edit {field}",{field:field.name||this.tr("Field {number}",{number:index+1})}));
          head.append(edit);card.append(head);
          if(actual)card.append(el("div",actual.entity_id||this.tr("Sensor registration pending"),"helper"));
          const detail=el("div",undefined,"source-field-body");detail.hidden=!isOpen;card.append(detail);
          const grid=el("div",undefined,"fields");detail.append(grid);
          this.field(grid,this.tr("Sensor name"),this.input(field.name,v=>{field.name=v;name.textContent=v||this.tr("Field {number}",{number:index+1});changed();},"text",{maxLength:60}));
          this.field(grid,this.tr("Value type"),this.selectControl([["number",this.tr("Number")],["text",this.tr("Text")]],field.type,v=>{field.type=v;if(v==="text")field.unit="";changed();render();}));
          if(draft.format==="json"){
            this.field(grid,this.tr("JSON field path"),this.input(field.path,v=>{field.path=v;path.textContent=v||this.tr("(root value)");changed();},"text",{maxLength:160,placeholder:"current.temperature_2m"}),this.tr("Empty means the root value."));
            if(discovered.length){
              const choices=[["",this.tr("Select discovered field…")],...discovered.map((p,i)=>[String(i+1),(p.path||"(root)")+" · "+p.type])];
              const discoveredControl=this.selectControl(choices,"",v=>{
                if(!v||!discovered[Number(v)-1])return;
                const p=discovered[Number(v)-1];field.path=p.path;field.type=p.type;if(p.type==="text")field.unit="";
                changed();render();
              });
              discoveryControls.push(discoveredControl);this.field(grid,this.tr("Discovered fields"),discoveredControl);
            }
          }
          if(field.type==="number")this.field(grid,this.tr("Unit (optional)"),this.input(field.unit,v=>{field.unit=v;changed();},"text",{maxLength:16}));
          const del=this.button(this.tr("Remove field"),()=>{draft.fields.splice(index,1);expanded.delete(field);changed();render();});
          del.disabled=busy||draft.fields.length===1;del.setAttribute("aria-label",this.tr("Remove {field}",{field:field.name||this.tr("Field {number}",{number:index+1})}));detail.append(del);sensors.panel.append(card);
        });
        body.append(sensors.panel);
        if(result){
          const preview=this.editorPanel(this.tr("Test response"));previewPanel=preview.panel;
          preview.panel.append(el("p",result.status,result.status==="OK"?"helper":"error"));
          const values=el("div",undefined,"source-preview-values");
          for(const v of result.values||[]){
            const item=el("div",undefined,"source-preview-value");item.append(el("div",v.name,"helper"),el("div",v.value==null?this.tr("Unavailable"):this.displayValue(v.value),"source-value"));values.append(item);
          }
          preview.panel.append(values);
          if(result.paths?.length)preview.panel.append(el("p",this.tr("{count} scalar fields discovered. Expand a sensor field to select a path and test again.",{count:result.paths.length}),"helper"));
          body.append(preview.panel);
        }
      }else library.panel.append(el("p",busy?this.tr("Loading sources…"):this.tr("Unable to load sources. Reload to try again."),"helper"));
      renderFooter();
    };
    this.localeViewBusy=()=>busy;this.localeViewRender=render;
    await load(this.sourceSelectedId);
  }
  async openDevicesView(){
    const body=el("div");this.content.replaceChildren(body);
    let data=null,busy=false,polling=false,feedback=null,generation=0,stale=false;
    const sceneDrafts=new Map(),rotationDrafts=new Map();
    const statusNames={online:"Online",offline:"Unavailable",not_loaded:"Companion not loaded",unknown:"Connection unknown",ambiguous:"Conflicting device links"};
    const update=async({manual=false}={})=>{
      if(busy||polling||!body.isConnected)return;
      // Do not change focused controls while the user is choosing an option.
      const focused=this.shadowRoot?.activeElement;
      if(!manual&&focused?.tagName==="SELECT")return;
      polling=true;const requestGeneration=generation;
      try{
        const result=await this.ws("devices/load");
        if(!body.isConnected||busy||generation!==requestGeneration)return;
        const recovered=stale;
        stale=false;
        if(!data||JSON.stringify(data)!==JSON.stringify(result)||manual||recovered){
          data=result;if(manual||recovered)feedback=null;render();
        }
      }catch(e){
        if(!body.isConnected||busy||generation!==requestGeneration)return;
        if(!stale||manual){stale=true;feedback={text:this.tr("Could not refresh device status: {error}",{error:e.message||String(e)}),error:true};render();}
      }finally{polling=false;}
    };
    const act=async(device,action,params={})=>{
      if(busy||stale||!body.isConnected)return;
      generation++;busy=true;this.busy=true;feedback=null;render();
      try{
        data=await this.ws("devices/action",{entry_id:device.id,action,...params});
        if(action==="activate_scene")sceneDrafts.delete(device.id);
        if(action==="assign_rotation")rotationDrafts.delete(device.id);
        feedback={text:device.title+": "+({activate_scene:this.tr("Scene activated."),return_to_clock:this.tr("Base clock selected."),assign_rotation:this.tr("Rotation assigned."),start_rotation:this.tr("Rotation started."),stop_rotation:this.tr("Rotation stopped.")})[action]};
      }catch(e){
        // Some commands can update local intent before a failed transport.
        // Refresh actual state without converting the original error to success.
        feedback={text:device.title+": "+this.errorText(e.message||String(e)),error:true};
        try{data=await this.ws("devices/load");}catch(_){stale=true;}
      }finally{busy=false;this.busy=false;if(body.isConnected)render();}
    };
    const render=()=>{
      body.replaceChildren();
      const top=this.editorPanel(this.tr("Devices"));body.append(top.panel);
      const refresh=this.button(this.tr("Refresh"),()=>update({manual:true}));refresh.disabled=busy;top.actions.append(refresh);
      top.panel.append(el("p",this.tr("Manage saved scenes and rotations on individual devices. Temporary notifications may still overlay the selected presentation. Native ESPHome controls remain on the device page."),"helper"));
      const notice=el("div","","save-notice");notice.setAttribute("role","status");notice.setAttribute("aria-live","polite");this.renderFeedback(notice,feedback);top.panel.append(notice);
      if(!data){top.panel.append(el("p",feedback?.error?this.tr("Unable to load devices."):this.tr("Loading devices…"),"helper"));return;}
      if(!data.devices.length){top.panel.append(el("p",this.tr("No OrbDeck companion devices configured. Add OrbDeck in Settings → Devices & services."),"helper"));return;}
      const grid=el("div",undefined,"device-grid");body.append(grid);
      for(const device of data.devices){
        const {panel,actions}=this.editorPanel(device.title);
        actions.append(el("span",this.tr(statusNames[device.status]||"Unknown"),"device-state "+device.status));grid.append(panel);
        const facts=el("div",undefined,"device-facts");panel.append(facts);
        const fact=(label,value)=>{const item=el("div",undefined,"device-fact");item.append(el("span",label),el("strong",value??"—"));facts.append(item);};
        fact(this.tr("Effective presentation"),device.presentation?(device.presentation+(device.presentation_layer?" · "+device.presentation_layer:"")):this.tr("Not reported"));
        fact(this.tr("Selected widget scene"),data.scenes.find(s=>s.id===device.scene_id)?.name??"—");
        fact(this.tr("Assigned rotation"),data.rotations.find(r=>r.id===device.rotation_id)?.name??this.tr("No rotation"));
        const rotationState=device.rotation_pending?this.tr("Pending restore"):device.rotation_waiting?this.tr("Waiting for conditions"):device.rotation_active?this.tr("Running"):device.rotation_enabled?this.tr("Enabled"):this.tr("Off");
        fact(this.tr("Rotation"),rotationState+(device.rotation_active&&device.step_number!=null?" · "+device.step_number+"/"+device.total_steps:""));
        if(device.rotation_step)fact(this.tr("Current step"),device.rotation_step);
        if(!device.can_display)panel.append(el("p",device.can_assign===false?this.tr("Multiple native or companion devices share this OrbDeck link. Resolve the conflict before controlling it."):this.tr("Display controls are unavailable. You can still change its saved rotation assignment."),"helper"));
        const sceneControls=el("div",undefined,"device-controls");panel.append(sceneControls);
        const sceneChoices=data.scenes.map(s=>[s.id,s.name]);
        const selectedScene=sceneDrafts.get(device.id);
        if(selectedScene&&!data.scenes.some(s=>s.id===selectedScene))sceneDrafts.delete(device.id);
        const sceneValue=sceneDrafts.get(device.id)??device.scene_id??data.scenes[0]?.id??"";
        const scenes=this.selectControl(sceneChoices,sceneValue,v=>sceneDrafts.set(device.id,v));
        scenes.disabled=busy||stale||!device.can_display||!sceneChoices.length;
        this.field(sceneControls,this.tr("Widget scene"),scenes);
        const sceneActions=el("div",undefined,"scene-actions");
        const activate=this.button(this.tr("Activate scene"),()=>act(device,"activate_scene",{scene_id:scenes.value}),true);
        activate.disabled=busy||stale||!device.can_display||!sceneValue;
        const clock=this.button(this.tr("Return to clock"),()=>act(device,"return_to_clock"));clock.disabled=busy||stale||!device.can_display;
        sceneActions.append(activate,clock);sceneControls.append(sceneActions);
        const rotationControls=el("div",undefined,"device-controls");panel.append(rotationControls);
        const cachedRotation=rotationDrafts.get(device.id);
        if(cachedRotation&&!data.rotations.some(r=>r.id===cachedRotation))rotationDrafts.delete(device.id);
        const selectedRotation=rotationDrafts.has(device.id)?rotationDrafts.get(device.id):(device.rotation_id??"");
        const rotations=this.selectControl([["",this.tr("No rotation")],...data.rotations.map(r=>[r.id,r.name])],selectedRotation,v=>{
          rotationDrafts.set(device.id,v);assign.disabled=busy||stale||device.can_assign===false||v===(device.rotation_id??"");
        });
        rotations.disabled=busy||stale||device.can_assign===false;
        this.field(rotationControls,this.tr("Rotation"),rotations,this.tr("An enabled rotation restarts if the assigned steps change and at least two remain. Disabled rotations stay off."));
        const rotationActions=el("div",undefined,"scene-actions");
        const assign=this.button(this.tr("Assign rotation"),()=>act(device,"assign_rotation",{rotation_id:rotations.value||null,revision:data.revision}));
        assign.disabled=busy||stale||device.can_assign===false||selectedRotation===(device.rotation_id??"");
        const start=this.button(this.tr("Start rotation"),()=>act(device,"start_rotation"),true);
        start.disabled=busy||stale||!device.can_display||device.rotation_active||device.total_steps<2;
        const stop=this.button(this.tr("Stop rotation"),()=>act(device,"stop_rotation"));
        stop.disabled=busy||stale||device.can_assign===false||!device.loaded||!(device.rotation_active||device.rotation_enabled||device.rotation_pending);
        rotationActions.append(assign,start,stop);rotationControls.append(rotationActions);
        if(device.total_steps<2)rotationControls.append(el("p",this.tr("Assign a saved rotation with at least two steps to start it."),"helper"));
        const links=el("div",undefined,"device-links");
        for(const [id,title] of [[device.companion_device_id,this.tr("Companion settings")],[device.native_device_id,this.tr("ESPHome controls / diagnostics")]]){
          if(!id)continue;
          const link=el("a",title);link.href="/config/devices/device/"+encodeURIComponent(id);links.append(link);
        }
        panel.append(links);
      }
    };
    this.localeViewBusy=()=>busy||polling;this.localeViewRender=render;
    render();await update({manual:true});
    if(body.isConnected)this.devicesTimer=setInterval(()=>update(),5000);
  }
  openBackupView(){
    const body=el("div");this.content.replaceChildren(body);
    let raw=null,preview=null,entities=Object.create(null),devices=Object.create(null),busy=false,ready=false,feedback=null,filename="";
    const invalidate=()=>{ready=false;feedback=null;applyButton.disabled=true;notice.textContent=this.tr("Mappings changed. Review a new preview before importing.");notice.hidden=false;notice.className="save-notice";};
    let applyButton,notice;
    const run=async work=>{
      if(busy)return;
      busy=true;this.busy=true;render();
      try{await work();}
      catch(e){feedback={text:this.errorText(e.message||String(e)),error:true};}
      finally{busy=false;this.busy=false;if(body.isConnected)render();}
    };
    const download=()=>run(async()=>{
      const bundle=await this.ws("configuration/export");
      const url=URL.createObjectURL(new Blob([JSON.stringify(bundle)+"\n"],{type:"application/json"}));
      const link=el("a");link.href=url;link.download="orbdeck-configuration-"+new Date().toISOString().slice(0,10)+".json";
      document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);
      feedback={text:this.tr("Saved configuration exported. Unsaved changes and HTTP headers are not included.")};
    });
    const check=async()=>{
      ready=false;
      preview=await this.ws("configuration/preview",{document:raw,entities,devices});
      ready=true;feedback={text:this.tr("Review the changes, entity IDs and device assignments below. Nothing has been saved yet.")};
    };
    const pick=async file=>{
      raw=null;preview=null;ready=false;entities=Object.create(null);devices=Object.create(null);filename=file.name;feedback=null;
      await run(async()=>{
        if(file.size>MAX_CONFIGURATION_FILE_BYTES)throw Error(this.tr("Configuration file exceeds 2 MiB."));
        raw=await file.text();await check();
      });
    };
    const apply=()=>run(async()=>{
      if(!ready||!preview)return;
      if(this.dirty&&!this.allowDiscard())return;
      if(!window.confirm(this.tr("Import this reviewed configuration? Existing conflicting items will be kept as separate copies. Selected device assignments may change. Previously enabled affected rotations restart if at least two steps remain.")))return;
      ready=false;
      const result=await this.ws("configuration/apply",{document:raw,entities,devices,token:preview.token,confirm:true});
      raw=null;preview=null;filename="";this.draft=null;this.dirty=false;this.scenes=[];this.revision=null;
      feedback=result.warning?{text:this.errorText(result.warning),error:true}:{text:this.tr("Configuration imported. Check your scenes, rotations and data sources. Re-enter required HTTP headers before using protected sources.")};
      this.status(result.warning?this.errorText(result.warning):this.tr("Configuration imported."),!!result.warning);
    });
    const render=()=>{
      body.replaceChildren();
      const backup=this.editorPanel(this.tr("Export configuration"));body.append(backup.panel);
      backup.actions.append(this.button(this.tr("Download configuration"),download,true));
      backup.panel.append(el("p",this.tr("Download saved scenes, rotations, API source definitions and device rotation assignments. HTTP headers, Wi-Fi and ESPHome credentials, runtime values and notifications are not included."),"helper"),el("p",this.tr("Keep a separate Home Assistant backup. The file may contain private entity names, text and API URLs; review it before sharing."),"helper"));
      const restore=this.editorPanel(this.tr("Import configuration"));body.append(restore.panel);
      const file=el("input");file.type="file";file.accept=".json,application/json";file.hidden=true;
      file.addEventListener("change",()=>{const selected=file.files?.[0];file.value="";if(selected)return pick(selected);});
      restore.actions.append(this.button(this.tr("Choose file"),()=>file.click()),file);
      restore.panel.append(el("p",filename||this.tr("Select an OrbDeck configuration JSON file (up to 2 MiB). Import merges into your library without deleting existing items."),"helper"));
      if(preview){
        const groups=[["Scenes",preview.scenes],["Rotations",preview.rotations],["API sources",preview.sources]];
        for(const [title,rows] of groups){
          const section=el("section",undefined,"source-field");
          section.append(el("h3",this.tr(title)+" · "+rows.length));
          if(!rows.length)section.append(el("p",this.tr("None"),"helper"));
          if(title==="API sources"&&rows.length)section.append(el("p",this.tr("New public API sources start polling after import. Protected sources wait until HTTP headers are configured."),"helper"));
          for(const row of rows){
            section.append(el("p",row.name+" — "+(row.action==="reuse"?this.tr("Keep existing"):this.tr("Add"))+(row.requires_headers?" · "+this.tr("HTTP headers required"):"")));
            if(row.url)section.append(el("p",row.url+" · "+this.tr("Fields: {fields}",{fields:row.fields.join(", ")}),"source-value helper"));
          }
          restore.panel.append(section);
        }
        if(preview.entities.length){
          const section=el("section",undefined,"source-field");
          section.append(el("h3",this.tr("Entity mappings")),el("p",this.tr("Review each destination entity ID. Missing entities may be kept intentionally, but widgets show no data until they exist. API field links are mapped automatically."),"helper"));
          const fields=el("div",undefined,"fields");section.append(fields);
          for(const row of preview.entities){
            const target=this.input(entities[row.from]??row.to,v=>{entities[row.from]=v.trim();invalidate();},"text",{maxLength:255});
            target.disabled=row.automatic;
            this.field(fields,row.from,target,row.automatic?this.tr("Imported or existing API sensor"):row.available?this.tr("Destination entity exists"):this.tr("Destination entity missing"),true);
          }
          restore.panel.append(section);
        }
        if(preview.devices.length){
          const section=el("section",undefined,"source-field");
          section.append(el("h3",this.tr("Device assignments")),el("p",this.tr("Choose which installed OrbDeck receives each rotation assignment, or skip it. Rotation activation state is not imported."),"helper"));
          const fields=el("div",undefined,"fields");section.append(fields);
          for(const row of preview.devices){
            const chosen=Object.hasOwn(devices,row.id)?devices[row.id]:row.target;
            this.field(fields,row.title,this.selectControl([["",this.tr("Skip assignment")],...preview.targets.map(t=>[t.id,t.title])],chosen??"",v=>{devices[row.id]=v||null;invalidate();}),row.rotation+(row.changes?" · "+this.tr("changes current assignment"):""),true);
          }
          restore.panel.append(section);
        }
      }
      const actions=el("div",undefined,"actions");notice=el("div","","save-notice");
      notice.setAttribute("role","status");notice.setAttribute("aria-live","polite");this.renderFeedback(notice,feedback);
      const review=this.button(this.tr("Review preview"),()=>run(check));review.disabled=busy||!raw;
      applyButton=this.button(this.tr("Import configuration"),apply,true);applyButton.disabled=busy||!ready;
      actions.append(notice,review,applyButton);restore.panel.append(actions);
      if(busy)for(const control of body.querySelectorAll("input,select,button"))control.disabled=true;
    };
    this.localeViewBusy=()=>busy;this.localeViewRender=render;
    render();
  }
  exportScene(){
    if(this.busy)return;
    const scene=this.scenes.find(s=>s.id===this.draft?.id);
    if(!scene)return;
    const url=URL.createObjectURL(new Blob([sceneFile(scene)],{type:"application/json"}));
    const a=el("a");a.href=url;a.download=sceneFilename(scene.name);
    document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
    this.status(this.tr("Saved scene exported. Unsaved changes are not included."));
  }
  async importScene(file){
    if(this.busy||this.view!=="scenes")return;
    if(file.size>MAX_SCENE_FILE_BYTES){this.status(this.tr("Scene file exceeds 64 KiB."),true);return;}
    this.setSceneBusy(true);this.render();
    try{
      const document=await file.text();
      const draft=await this.ws("import",{revision:this.revision,document});
      if(!this.allowDiscard())return;
      this.open(draft);this.dirty=true;
      this.status(this.tr("Scene imported as a new draft. Check the entities and save to add it to the library."));
      this.setSaveFeedback({text:this.tr("Imported draft. Review the entities, then save as a new scene."),error:false,slot:0});
    }catch(e){this.status(this.errorText(e.message||String(e)),true);}
    finally{this.setSceneBusy(false);this.render();}
  }
  async deleteScene(){
    if(this.busy||!this.draft?.id||this.scenes.length<=1)return;
    const scene=this.scenes.find(s=>s.id===this.draft.id);
    if(!scene)return;
    const warning=this.tr('Delete "{name}"? This removes the shared scene for all OrbDeck devices. Rotation steps using it will be skipped; devices using it will select a remaining scene.',{name:scene.name})+(this.dirty?" "+this.tr("Unsaved changes to this scene will be lost."):"");
    if(!window.confirm(warning))return;
    this.setSceneBusy(true);this.render();this.status(this.tr("Deleting shared scene…"));
    try{
      await this.ws("delete",{revision:this.revision,scene_id:scene.id});
      this.open(null);
      if(await this.load(null))this.status(this.tr("Shared scene deleted."));
    }catch(e){this.status(this.errorText(e.message||String(e)),true);}
    finally{this.setSceneBusy(false);this.render();}
  }
  syncSaveFeedback(){
    const feedback=this.saveFeedback;
    this.renderFeedback(this.saveNotice,feedback);
    const invalidSlot=feedback?.error?feedback.slot:0;
    (this.orbButtons||[]).forEach((button,i)=>button.classList.toggle("invalid",invalidSlot===i+1));
    this.settingsPanel?.classList.toggle("invalid",!!invalidSlot&&invalidSlot===this.selectedSlot);
  }
  setSaveFeedback(feedback){this.saveFeedback=feedback;this.syncSaveFeedback();}
  showSaveError(message){
    const slot=errorOrb(message);
    const detail=slot?String(message).replace(/^Orb [1-5]: /,""):String(message);
    const localized=slot?this.tr("Orb {number}: {message}",{number:slot,message:this.errorText(detail)}):this.errorText(detail);
    this.setSaveFeedback({text:localized,error:true,slot});
    if(slot&&slot!==this.selectedSlot){this.selectedSlot=slot;this.render();}
    this.status(localized,true);
  }
  async save(){
    if(this.busy||!this.dirty||!this.draft)return;
    for(const [i,s] of Object.entries(this.draft.slots)){
      if(mdiSlot(s)&&(!validMdiName(s.icon)||(this.mdiPreview?.entries.get(s.icon)?.known&&!this.mdiPreview.mask(s)))){
        this.showSaveError("Orb "+i+": select an icon from the included MDI 7.4.47 library.");return;
      }
      if(s.kind==="countdown"){
        if(!COUNTDOWN_SOURCES.some(([v])=>v===s.countdown_source)||!Object.hasOwn(COUNTDOWN_FACTORS,s.countdown_unit)){this.showSaveError("Orb "+i+": invalid countdown settings.");return;}
        if(s.countdown_source==="target"){
          if(countdownTarget(s.countdown_target,this._hass.config?.time_zone)===null){this.showSaveError("Orb "+i+": enter a valid, unambiguous target date and time.");return;}
          continue;
        }
        if(s.countdown_source==="timer"&&!s.entity_id.startsWith("timer.")){this.showSaveError("Orb "+i+": select a Home Assistant timer.");return;}
      }
      if(s.kind!=="disabled"&&s.kind!=="date"&&s.kind!=="analog"&&!((s.kind==="span_text"||s.kind==="text")&&!s.entity_id)&&(!validEntityId(s.entity_id)||(["weather","calendar"].includes(s.kind)&&!s.entity_id.startsWith(s.kind+".")))){this.showSaveError("Orb "+i+": select a valid source entity.");return;}}
    this.setSceneBusy(true);this.setSaveFeedback(null);this.status(this.tr("Saving shared scene…"));
    try{const result=await this.ws("save",{revision:this.revision,scene_id:this.draft.id,name:this.draft.name,slots:this.draft.slots});this.dirty=false;this.draft.id=result.scene_id;this.sceneSelectedId=result.scene_id;this.sceneSelectedSlot=this.selectedSlot;
      if(await this.load(result.scene_id,this.selectedSlot)){
        this.setSaveFeedback({text:this.tr("Shared scene saved."),error:false,slot:0});this.status(this.tr("Shared scene saved."));
      }else this.showSaveError("Scene saved, but reload failed. Reload the editor before editing again.");}
    catch(e){this.showSaveError(e.message||String(e));}finally{this.setSceneBusy(false);}
  }
}
if(!customElements.get("orbdeck-editor-panel"))customElements.define("orbdeck-editor-panel",OrbDeckEditor);
