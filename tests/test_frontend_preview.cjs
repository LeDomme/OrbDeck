// Run with node tests/test_frontend_preview.cjs
// Test logical coordinates and RGB565 quantization without a real browser.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const root=path.join(__dirname,"..");
const read=p=>fs.readFileSync(path.join(root,p),"utf8");
const ctx=vm.createContext({HTMLElement:class {}, customElements:{get:()=>true}});
vm.runInContext(read("custom_components/orbdeck/frontend/editor.js"),ctx);
const run=s=>vm.runInContext(s,ctx);
const json=s=>JSON.parse(run("JSON.stringify("+s+")"));
assert.deepEqual(JSON.parse(run('sceneFile({id:"private",name:"Office",slots:{"1":{kind:"disabled"}},rotation:[]})')),{
  format:"orbdeck.scene",version:1,scene:{name:"Office",slots:{"1":{kind:"disabled"}}}
});
assert.equal(run('sceneFilename("Office / Test")'),"orbdeck-Office-Test.json");
const cpp=read("firmware/clock_renderer.h"), layout=read("firmware/widget_layout.h");
const font=Array.from(cpp.match(/static constexpr uint8_t font\[\]\[7\] = \{([\s\S]*?)\n  \};/)[1].matchAll(/\{([\d,]+)\}/g),m=>m[1].split(",").map(Number));
const bands=Object.fromEntries(Array.from(layout.matchAll(/inline constexpr TextBand (\w+)\{([^}]+)\};/g),m=>[m[1],m[2].split(",").map(Number)]));
const ring=Array.from(cpp.match(/static constexpr int16_t ring\[\]\[2\] = \{(.*?)\};/)[1].matchAll(/\{(\d+),(\d+)\}/g),m=>[+m[1],+m[2]]);
assert.deepEqual(json("PIXEL_FONT"),font);
const widgetGroups=json("WIDGET_GROUPS");
assert.deepEqual(widgetGroups.map(([name])=>name),["","Values & status","Data visualization","Time & environment","Multi-Orb"]);
assert.deepEqual(json("KINDS"),["disabled","sensor","large","status","text","gauge","progress","graph","date","calendar","weather","analog","countdown","span_value","span_text","span_progress","span_graph"]);
assert.deepEqual([...json("KINDS")].sort(),Object.keys(json("KIND_NAMES")).sort());
assert.equal(new Set(json("KINDS")).size,17);
assert.equal(run('KIND_NAMES.text'),"Text");
assert.equal(run('KIND_NAMES.analog'),"Analog Clock");
assert.deepEqual(json('analogPoint(180,100)'),[220,120]);
assert.deepEqual(json('analogPoint(540,100)'),[20,120]);
assert.equal(run('analogDisplay({clock_timezone:"Asia/Kathmandu"}, "UTC",new Date("2026-12-15T12:00:15Z")).time'),63915);
assert.equal(run('analogDisplay({clock_timezone:"local",clock_seconds:false}, "Europe/Berlin",new Date("2026-12-15T12:00:15Z")).time'),46800);
assert.equal(run('analogDisplay({clock_timezone:"Europe/Berlin"}, "UTC",new Date("2026-03-29T00:59:59Z")).time'),7199);
assert.equal(run('analogDisplay({clock_timezone:"Europe/Berlin"}, "UTC",new Date("2026-03-29T01:00:00Z")).time'),10800);
assert.equal(run('analogDisplay({clock_timezone:"No/Such_Zone"}, "UTC").time'),-1);
const analogRaster=json('(()=>{const calls=[];drawWidgetRaster({fillStyle:"",fillRect(...a){calls.push(a);}},{color:"teal",label:"BERLIN",time:46815,seconds:true},"analog");return calls;})()');
assert.ok(analogRaster.length>500);
assert.ok(analogRaster.some(a=>a[1]>=151&&a[1]<183&&a[2]===1&&a[3]===1));
assert.deepEqual(json('dateDisplay({date_view:"month",date_language:"de"},"Europe/Berlin","en",new Date("2026-12-15T12:00:00Z"))'),{label:"DEZ 2026",value:"15/31",unit:"KW 51",progress:1,color:"#35d6ca"});
assert.equal(run('dateDisplay({date_view:"month"},"UTC","en",new Date("2024-02-29T12:00:00Z")).value'),"29/29");
assert.equal(run('dateDisplay({date_view:"month"},"UTC","en",new Date("2021-01-01T12:00:00Z")).unit'),"W 53");
const monthRaster=json('(()=>{const calls=[];drawWidgetRaster({fillStyle:"",fillRect(...a){calls.push(a);}},{label:"DEZ 2026",value:"15/31",unit:"KW 51",progress:1,color:"teal"},"month");return calls;})()');
assert.ok(monthRaster.some(a=>a.join(",")==="67,116,18,17"));
const monthDigits=Array.from(layout.match(/MONTH_DIGITS\[10\]\[5\] = \{([\s\S]*?)\n\};/)[1].matchAll(/\{([\d,]+)\}/g),m=>m[1].split(",").map(Number));
assert.deepEqual(json("MONTH_DIGITS"),monthDigits);
for(let weekday=0;weekday<7;weekday++){
  for(let day=1;day<=31;day++){
    const [x,y]=json("monthCell("+weekday+","+day+")");
    for(const a of [x-9,x+8])for(const b of [y-1,y+15])assert.ok((a-120)**2+(b-120)**2<=105**2);
    if((weekday+day-1)%7!==6&&day<31)assert.equal(json("monthCell("+weekday+","+(day+1)+")")[0]-x-14,8);
  }
}
assert.ok(monthRaster.some(a=>a[2]===2&&a[3]===3));
const agendaRaster=json('(()=>{const calls=[];drawWidgetRaster({fillStyle:"",fillRect(...a){calls.push(a);}},{label:"TODAY",value:"09:00MEETING   15:30ZAHNARZT  01",color:"teal"},"agenda");return calls;})()');
assert.ok(agendaRaster.length>500);
assert.ok(agendaRaster.some(a=>a[1]>=159&&a[1]<188&&a[2]===2&&a[3]===2));
assert.equal(run('singleOrbText("  Druck\\n  fertig ")'),"DRUCK FERTIG");
assert.equal(run('singleOrbText("ÄÖÜ ß µ ² ³ ₂")'),"ÄÖÜ ß µ ² ³ ₂");
assert.equal(run('singleOrbText("X".repeat(80))'),"X".repeat(31)+"…");
assert.deepEqual(json('fitWrappedText("ONLINE").lines.map(l=>"ONLINE".slice(l.offset,l.offset+l.length))'),["ONLINE"]);
assert.deepEqual(json('fitWrappedText("DRUCK FERTIG").lines.map(l=>"DRUCK FERTIG".slice(l.offset,l.offset+l.length))'),["DRUCK","FERTIG"]);
assert.equal(run('display({kind:"text",label:"Hallo",entity_id:"",color:"teal"}).value'),"HALLO");
assert.equal(run('display({kind:"text",entity_id:"sensor.status",color:"teal"},{state:"unavailable"}).empty'),"NO DATA");
for(const message of ["ONLINE","DRUCK FERTIG","GARAGE TOR IST OFFEN","A".repeat(32)]){
  const fit=json('fitWrappedText('+JSON.stringify(message)+')');
  assert.ok(fit.lines.length>=1&&fit.lines.length<=4);
  assert.equal(fit.lines.map(l=>message.slice(l.offset,l.offset+l.length)).join("").replaceAll(" ",""),message.replaceAll(" ",""));
  for(const l of fit.lines){
    const right=l.x+(6*l.length-2)*fit.step+fit.dot-1,bottom=l.y+6*fit.step+fit.dot-1;
    for(const x of [l.x,right])for(const y of [l.y,bottom])assert.ok((x-120)**2+(y-120)**2<=105**2);
  }
}
assert.equal(run('validEntityId("sensor.test")'),true);
assert.equal(run('validEntityId("sensor."+"a".repeat(250))'),false);
assert.equal(run('validEntityId(123)'),false);
assert.equal(run('errorOrb("Orb 4: invalid_widget_icon")'),4);
assert.equal(run('errorOrb("Configuration changed")'),0);
const mockEditor=Object.create(run("OrbDeckEditor.prototype"));
mockEditor.selectedSlot=1;mockEditor.render=()=>{};mockEditor.status=(message,error)=>{assert.equal(message,"Orb 4: Select an OrbDeck symbol or an MDI icon from the included library (7.4.47).");assert.equal(error,true);};
const mark=()=>({invalid:false,classList:{toggle(name,value){this.owner.invalid=value;}}});
const marks=Array.from({length:5},()=>mark());const panel=mark();
for(const m of [...marks,panel])m.classList.owner=m;
mockEditor.orbButtons=marks;mockEditor.settingsPanel=panel;mockEditor.saveNotice={};
mockEditor.showSaveError("Orb 4: invalid_widget_icon");assert.equal(mockEditor.selectedSlot,4);
// Render refreshes the same feedback into newly created controls.
mockEditor.syncSaveFeedback();
assert.equal(mockEditor.saveNotice.hidden,false);
assert.equal(mockEditor.saveNotice.textContent,"Orb 4: Select an OrbDeck symbol or an MDI icon from the included library (7.4.47).");
assert.equal(mockEditor.saveNotice.className,"save-notice error");
assert.deepEqual(marks.map(m=>m.invalid),[false,false,false,true,false]);
assert.equal(panel.invalid,true);
mockEditor.selectedSlot=2;mockEditor.syncSaveFeedback();assert.equal(panel.invalid,false);
mockEditor.setSaveFeedback({text:"Shared scene saved.",error:false,slot:0});
assert.equal(mockEditor.saveNotice.className,"save-notice");
assert.deepEqual(marks.map(m=>m.invalid),[false,false,false,false,false]);
mockEditor.setSaveFeedback(null);assert.equal(mockEditor.saveNotice.hidden,true);assert.equal(mockEditor.saveNotice.textContent,"");
const icons=Array.from(cpp.match(/inline constexpr uint16_t WIDGET_ICONS\[\]\[16\] = \{([\s\S]*?)\n\};/)[1].matchAll(/\{([\d,]+)\}/g),m=>m[1].split(",").map(Number));
assert.deepEqual(json("WIDGET_ICONS"),icons);
assert.equal(icons.length,12);
// Water is precisely the humidity droplet, excluding the percent mark,
// translated four cells to the center of the 16x16 canvas.
assert.deepEqual(icons[10],icons[1].map(row=>(row&0xfe00)>>>4));
assert.equal(json('display({kind:"sensor",entity_id:"sensor.test",icon:"power",color:"teal",decimals:1},{state:"10",attributes:{}})').icon,3);
for(let id=1;id<=12;id++){
  const commands=json(`(()=>{const calls=[];drawWidgetRaster({fillStyle:"",fillRect(...a){calls.push(a);}},{label:"TEST",value:"10",unit:"W",color:"teal",icon:${id}},"sensor");return calls;})()`);
  const pixels=commands.filter(([x,y,w,h])=>x>=88&&x<152&&y>=72&&y<136&&w===4&&h===4);
  assert.equal(pixels.length,icons[id-1].reduce((n,row)=>n+row.toString(2).replaceAll("0","").length,0));
}
// Verify every shipped MDI mask reaches the exact same 24×24 display cells.
// This also catches accidentally reversed byte/bit order and missing runs.
const mdiCatalog=JSON.parse(require("node:zlib").gunzipSync(fs.readFileSync(path.join(root,"custom_components/orbdeck/mdi_catalog.json.gz"))));
const raster=run("drawWidgetRaster");
assert.equal(Object.keys(mdiCatalog).length,7447);
for(const [name,encoded] of Object.entries(mdiCatalog)){
  const mask=Array.from(Buffer.from(encoded,"base64"));
  const reconstructed=Buffer.alloc(72);
  raster({fillStyle:"",fillRect(x,y,w,h){
    if(x<84||x>=156||y<68||y>=140||h!==3)return;
    assert.equal((x-84)%3,0,name);assert.equal((y-68)%3,0,name);
    assert.equal(w%3,0,name);assert.ok(x+w<=156,name);
    const row=(y-68)/3;
    for(let col=(x-84)/3;col<(x-84+w)/3;col++)reconstructed[row*3+Math.floor(col/8)]|=0x80>>(col%8);
  }},{label:"TEST",value:"10",unit:"W",color:"teal",mdiMask:mask},"sensor");
  assert.deepEqual(reconstructed,Buffer.from(encoded,"base64"),name);
}
assert.equal(JSON.parse(run('sceneFile({name:"MDI",slots:{"1":{kind:"sensor",icon:"mdi:thermometer"}}})')).version,4);
assert.ok(run('validMdiName("mdi:molecule-co2")'));
assert.equal(run('validMdiName("mdi:../etc/passwd")'),false);
assert.equal(run('validMdiMask(Array(72).fill(0))'),false);
assert.equal(run('validMdiMask(Array(72).fill(256))'),false);
assert.deepEqual(json("TEXT_BANDS"),bands);
assert.deepEqual(json("[1,2,3,4,5].map(i=>spanSegment(72,i))"),[100,100,100,60,0]);
assert.equal(run('multiOrbChars("OK")')," OK  ");
assert.equal(run('multiOrbChars("READY NOW")'),"READY");
assert.equal(run('multiOrbChars("ÄÖÜ")')," ÄÖÜ ");
assert.equal(run('multiOrbChars("123.45",true,2)'),"123.5");
assert.equal(run('multiOrbChars("-42",true,0)'),"  -42");
assert.equal(run('multiOrbChars("123456",true,0)')," OVFL");
assert.equal(run('multiOrbChars("unavailable",true,0)'),null);
assert.deepEqual(json('multiOrbDisplay({kind:"span_text",entity_id:"",label:"OK",color:"teal"},null,1)'),{blank:true});
assert.equal(run('multiOrbDisplay({kind:"span_text",entity_id:"",label:"OK",color:"teal"},null,2).value'),"O");
assert.deepEqual(json('multiOrbDisplay({kind:"span_value",entity_id:"sensor.x",color:"teal"},{state:"unavailable"},3)'),{empty:"NO DATA"});
assert.equal(run('KIND_NAMES.span_progress'),"Multi-Orb Progress");
assert.equal(run('multiOrbChars("OK",false,0,"left")'),"OK   ");
assert.equal(run('multiOrbChars("OK",false,0,"right")'),"   OK");
assert.equal(run('multiOrbDisplay({kind:"span_text",label:"DRUCK FERTIG",marquee_mode:"off",color:"teal"},null,1,7).value'),"D");
assert.equal(run('multiOrbDisplay({kind:"span_text",label:"OK",marquee_mode:"always",color:"teal"},null,1,1).value'),"K");
assert.equal(run('marqueeWindow("A",0)'),"A    ");
assert.equal(run('marqueeWindow("A",1)'),"    A");
assert.equal(run('textLayoutProgress({text_alignment:"left",text_size:"small",text_max_lines:"2"})'),21);
assert.equal(run('textLayoutProgress({})'),-1);
assert.deepEqual(json('MARQUEE_MS'),{slow:1000,normal:500,fast:250});
for(const alignment of ["center","left","right"]){
  for(const label of ["OK","TEST"]){
    const steps=json(`["auto","medium","small"].map(text_size=>{
      const slot={kind:"text",label:${JSON.stringify(label)},text_alignment:${JSON.stringify(alignment)},text_size,text_max_lines:"2"};
      const value=display(slot);
      return fitWrappedText(value.value,value.format??-1).step;
    })`);
    assert.deepEqual(steps,[label==="OK"?16:8,6,4]);
  }
}
for(let format=0;format<=35;format++){
  for(const message of ["DRUCK FERTIG","GARAGE TOR IST OFFEN","A B C D E F G H I J","ABCDEFGHIJKLMNOPQRSTUVWXYZ123456"]){
    const fit=json('fitWrappedText('+JSON.stringify(message)+','+format+')');
    assert.ok(fit&&fit.lines.length<=format%4+1&&fit.step<=([26,6,4][Math.floor(format/4)%3]));
    const lines=fit.lines;
    assert.equal(lines.map(l=>message.slice(l.offset,l.offset+l.length)).join("").replaceAll(" ",""),message.replaceAll(" ",""));
    for(const l of lines){
      const right=l.x+(6*l.length-2)*fit.step+fit.dot-1,bottom=l.y+6*fit.step+fit.dot-1;
      for(const x of [l.x,right])for(const y of [l.y,bottom])assert.ok((x-120)**2+(y-120)**2<=105**2);
      if(Math.floor(format/12)===1)assert.equal(l.x,lines[0].x);
      if(Math.floor(format/12)===2)assert.equal(l.x+6*l.length*fit.step,lines[0].x+6*lines[0].length*fit.step);
    }
  }
}
assert.equal(json('display({kind:"text",label:"HELLO",text_alignment:"right",text_size:"small",text_max_lines:"2",color:"teal"})').format,33);
assert.equal(JSON.parse(run('sceneFile({name:"Formatted",slots:{1:{kind:"text",text_alignment:"left"},2:{kind:"countdown"}}})')).version,3);
assert.equal(run('marqueeWindow("ABCDEF",0)'),"ABCDE");
assert.equal(run('marqueeWindow("ABCDEF",1)'),"BCDEF");
assert.equal(run('marqueeWindow("ABCDEF",6)'),"   AB");
assert.equal(run('marqueeWindow("ABCDEF",9)'),"ABCDE");
assert.equal(run('KIND_NAMES.span_graph'),"Multi-Orb Graph");
assert.deepEqual(json('splitSpanGraph([])'),[]);
assert.deepEqual(json('splitSpanGraph([0,100]).map(s=>s[0])'),[0,20,40,60,80]);
assert.deepEqual(json('splitSpanGraph([0,100]).map(s=>s[6])'),[20,40,60,80,100]);
assert.deepEqual(json('splitSpanGraph([50,50])'),Array.from({length:5},()=>Array(7).fill(50)));
const multiGraphRaster=json('(()=>{const calls=[];drawWidgetRaster({fillStyle:"",fillRect(...a){calls.push(a);}},{label:"POWER",value:"72",unit:"W",color:"teal"},"span_graph",[0,100],100,1);return calls;})()');
assert.ok(multiGraphRaster.some(a=>a.join(",")==="18,156,1,1"));
assert.ok(multiGraphRaster.some(a=>a.join(",")==="222,140,1,1"));
assert.equal(run('multiOrbDisplay({kind:"span_text",entity_id:"",label:"DRUCK FERTIG",color:"teal"},null,1,1).value'),"R");
assert.deepEqual(json("[1,2,3,4,5].map(i=>spanSegment(0,i))"),[0,0,0,0,0]);
assert.deepEqual(json("[1,2,3,4,5].map(i=>spanSegment(100,i))"),[100,100,100,100,100]);
const spanCommands=json('(()=>{const calls=[];drawWidgetRaster({fillStyle:"",fillRect(...a){calls.push(a);}},{label:"PRINT",percent:72,color:"teal"},"span_progress",[],100,4);return calls;})()');
assert.ok(spanCommands.some(a=>a.join(",")==="10,100,220,40"));
assert.ok(spanCommands.some(a=>a.join(",")==="10,100,132,40"));
assert.ok(run("fitWidgetText(3,TEXT_BANDS.LARGE_VALUE).step")>run("fitWidgetText(3,TEXT_BANDS.WIDGET_VALUE).step"));
const largeCommands=json(`(()=>{const calls=[];drawWidgetRaster({fillStyle:"",fillRect(...a){calls.push(a);}},{label:"TEST",value:"21",unit:"C",color:"teal"},"large");return calls;})()`);
const largeNoLabel=json(`(()=>{const calls=[];drawWidgetRaster({fillStyle:"",fillRect(...a){calls.push(a);}},{label:"OTHER",value:"21",unit:"C",color:"teal"},"large");return calls;})()`);
assert.deepEqual(largeCommands,largeNoLabel);
const datePreview=json('dateDisplay({date_language:"auto",color:"teal"},"Europe/Berlin","de",new Date("2026-12-11T23:30:00Z"))');
// Hex letter case does not change the represented RGB color.
assert.deepEqual({...datePreview,color:datePreview.color.toUpperCase()},{label:"SAMSTAG",value:"12.12.",unit:"2026",color:"#35D6CA"});
assert.equal(json('dateDisplay({date_language:"en",color:"teal"},"UTC","de",new Date("2026-12-11T23:30:00Z"))').label,"FRIDAY");
assert.equal(json('dateDisplay({},"Not/AZone","en")').empty,"NO DATA");
assert.deepEqual(json('calendarDisplay({color:"teal"},{state:"off",attributes:{message:"Appointment",start_time:"2026-12-11T23:30:00Z"}},"Europe/Berlin")'),{label:"APPOINTME…",value:"00:30",unit:"12.12.",color:"#35d6ca"});
assert.deepEqual(json('calendarDisplay({label:"PRIVATE",color:"teal"},{state:"on",attributes:{message:"Secret",start_time:"2026-12-11",all_day:true}},"Europe/Berlin")'),{label:"PRIVATE",value:"ALL DAY",unit:"11.12.",color:"#35d6ca"});
assert.equal(json('calendarDisplay({},{state:"off",attributes:{}},"UTC")').empty,"NO DATA");
assert.ok(bands.WEATHER_UNIT[0]-bands.WEATHER_VALUE[1]>=7);
assert.equal(run("fitWidgetText(2,TEXT_BANDS.WEATHER_UNIT).step"),2);
assert.deepEqual(json("GAUGE_RING"),ring);
assert.equal(run("PIXEL_GLYPHS.length"),55);
assert.equal(run('calendarTitle("TESTEINTRAG")'),"TESTEINTR…");
assert.equal(run('calendarTitle("1234567890")'),"1234567890");
assert.equal(run('calendarTitle("123456789  more")'),"123456789…");
assert.equal(run('calendarTitle("ÄÖÜß Testeintrag")'),"ÄÖÜß TEST…");
for(const [name,b] of Object.entries(bands)){
  for(let n=1;n<=10;n++){
    const actual=json("fitWidgetText("+n+",TEXT_BANDS."+name+")");
    const [top,bottom,maxStep,maxWidth,r=105]=b;
    let expected=null;
    for(let step=Math.min(maxStep,Math.floor((bottom-top)/7),Math.floor(maxWidth/(6*n-1)));step>=1;step--){
      const x=Math.floor((240-(6*n-1)*step)/2),y=top+Math.floor((bottom-top-7*step)/2),dot=Math.max(1,step-1);
      const right=x+(6*n-2)*step+dot-1,last=y+6*step+dot-1;
      if([[x,y],[right,y],[x,last],[right,last]].every(([a,b])=>(a-120)**2+(b-120)**2<=r*r)){expected={x,y,step,dot};break;}
    }
    assert.deepEqual(actual,expected,name+" length "+n);
  }
}
assert.equal(run('rgb565Color("#FF0000")'),"#FF0000");
assert.equal(run('rgb565Color("#35D6CA")'),"#31D7CE");
assert.equal(run('valueText("2.5",0)'),"2");
assert.equal(run('valueText("-2.5",0)'),"-2");
assert.equal(run('valueText("3.5",0)'),"4");
assert.equal(run('valueText("1.125",2)'),"1.12");
assert.equal(run('valueText("1.135",2)'),"1.14");
assert.equal(run('valueText("1e100",2)'),"1.00E+100".length<=8?"1.00E+100":"1.0E+100");
assert.equal(run('percentValue(2.5,0,100)'),2);
assert.deepEqual(json('normalizedPreviewHistory([0,5,10],{graph_auto_scale:true})'),[5,50,95]);
assert.deepEqual(json('normalizedPreviewHistory([4,4],{graph_auto_scale:true})'),[50,50]);
const commands=json(`(()=>{
  const calls=[],c={fillStyle:"",fillRect(...args){calls.push([...args,this.fillStyle]);}};
  drawWidgetRaster(c,{label:"CO₂",value:"23.5",unit:"°C",color:"#FFB030",percent:50},"progress");
  return calls;
})()`);
assert.deepEqual(commands[0],[0,0,240,240,"#000000"]);
assert.ok(commands.some(c=>c[0]===55&&c[1]===190&&c[2]===130&&c[3]===12));
assert.ok(commands.some(c=>c[0]===55&&c[1]===190&&c[2]===65&&c[3]===12));
assert.ok(commands.every(c=>c.slice(0,4).every(Number.isInteger)));
assert.deepEqual(json(`(()=>{const calls=[];drawWidgetRaster({fillStyle:"",fillRect(...a){calls.push(a);}},{blank:true},"disabled");return calls;})()`),[[0,0,240,240]]);
const weather=json('display({kind:"weather",entity_id:"weather.home",decimals:1,color:"teal"},{state:"rainy",attributes:{temperature:-2.5,temperature_unit:"°C"}})');
assert.equal(weather.condition,5);assert.equal(weather.label,"RAIN");assert.equal(weather.value,"-2.5");assert.equal(weather.unit,"°C");
assert.equal(json('display({kind:"weather",entity_id:"weather.home",weather_period:"tomorrow",decimals:1,color:"teal"},{state:"rainy",attributes:{temperature:12,temperature_unit:"°C"}})').label,"TOMORROW");
assert.equal(json('display({kind:"weather",entity_id:"weather.home",color:"teal"},{state:"cloudy",attributes:{}})').empty,"NO DATA");
for(let condition=0;condition<=14;condition++){
  const output=json(`(()=>{const calls=[];drawWidgetRaster({fillStyle:"",fillRect(...a){calls.push(a);}},{label:"WEATHER",value:"12",unit:"°C",color:"teal",condition:${condition}},"weather");return calls;})()`);
  assert.ok(output.length>100);
}
console.log("Firmware preview geometry, font, RGB565 and widget raster tests passed.");


// Verify Recorder precedence, deduplication, period changes, fallback and stale responses.
(async()=>{
  const History=run("GraphPreviewHistory");
  const history=new History(), requests=[];
  const request=(entity,minutes)=>new Promise(resolve=>requests.push({entity,minutes,resolve}));
  let updates=0;
  const changed=()=>updates++;
  const state={"sensor.test":{state:"42"}};
  const slot={kind:"graph",entity_id:"sensor.test",graph_minutes:60};
  const flush=()=>new Promise(resolve=>setImmediate(resolve));
  history.update({1:slot,2:slot},state,request,changed,1000);
  history.update({1:slot,2:slot},state,request,changed,2000);
  await flush();
  assert.equal(requests.length,1);
  assert.equal(history.source(slot),"loading");
  requests[0].resolve({samples:[10,20,30]});
  await flush();
  assert.equal(history.source(slot),"Recorder");
  assert.deepEqual(Array.from(history.values(slot)),[10,20,30]);
  history.update({1:slot},state,request,changed,16000);
  await flush();
  assert.equal(requests.length,1);
  const other={...slot,graph_minutes:180};
  history.update({1:other},state,request,changed,17000);
  await flush();
  assert.equal(requests[1].minutes,180);
  history.update({1:slot},state,request,changed,18000);
  await flush();
  requests[1].resolve({samples:[90,99]});
  requests[2].resolve({samples:[]});
  await flush();
  assert.equal(history.source(slot),"live fallback");
  assert.deepEqual(Array.from(history.values(slot)),[42]);
  history.update({1:slot},{"sensor.test":{state:"43"}},request,changed,33000);
  assert.deepEqual(Array.from(history.values(slot)),[42,43]);
  history.update({1:slot},{"sensor.test":{state:"unavailable"}},request,changed,34000);
  assert.equal(history.values(slot).length,0);
  assert.equal(updates,2);
  console.log("Recorder preview history cache and fallback tests passed.");
})().catch(err=>{console.error(err);process.exitCode=1;});


assert.deepEqual(json('(()=>{const s=["a","b","c"];moveRotationStep(s,1,-1);moveRotationStep(s,1,1);return s;})()'),["b","c","a"]);
assert.equal(run('moveRotationStep(["a"],0,-1)'),false);
assert.equal(run('moveRotationStep(["a"],0,1)'),false);
assert.deepEqual(json('(()=>{const s=[{scene_id:"a",duration:20,condition:{entity_id:"binary_sensor.test",state:"on"}},{scene_id:"b",duration:5},{scene_id:"c",duration:30}];reorderRotationStep(s,0,2);return s;})()'),[
  {scene_id:"b",duration:5},{scene_id:"c",duration:30},{scene_id:"a",duration:20,condition:{entity_id:"binary_sensor.test",state:"on"}}
]);
assert.equal(run('reorderRotationStep(["a","a"],0,1)'),false);
assert.equal(run('reorderRotationStep(["a","b"],0,0)'),false);
assert.equal(run('reorderRotationStep(["a","b"],0,2)'),false);
assert.equal(run('reorderRotationStep(["a","b"],0,0.5)'),false);
assert.equal(run('(()=>{const slots=Object.fromEntries([1,2,3,4,5].map(i=>[i,fresh()]));return swapSceneSlots(slots,1,2);})()'),false);
for(const kind of json("MULTI_ORB_KINDS")){
  assert.equal(run('(()=>{const slots=Object.fromEntries([1,2,3,4,5].map(i=>[i,{...fresh(),kind:'+JSON.stringify(kind)+'}]));return swapSceneSlots(slots,1,5);})()'),false);
}

console.log("Rotation step ordering tests passed.");

(async()=>{
  const Preview=run("WeatherPreview"), preview=new Preview(), requests=[];
  const states={"weather.home":{state:"sunny",attributes:{temperature:30}}};
  const a={kind:"weather",entity_id:"weather.home",weather_period:"today"}, b={...a,weather_period:"tomorrow"};
  const request=id=>new Promise(resolve=>requests.push({id,resolve}));
  const flush=()=>new Promise(resolve=>setImmediate(resolve));
  preview.update({1:a,2:b},states,request,()=>{},1000);
  preview.update({1:a,2:b},states,request,()=>{},2000);
  await flush();assert.equal(requests.length,1);
  assert.equal(preview.state(a,states["weather.home"]),null);
  requests[0].resolve({tomorrow:{state:"rainy",attributes:{temperature:12}}});
  await flush();assert.equal(preview.state(b,states["weather.home"]).state,"rainy");
  assert.equal(preview.state(a,states["weather.home"]),null);
  preview.clear();assert.equal(preview.state(b,states["weather.home"]),null);
  console.log("Daily forecast preview cache tests passed.");
})().catch(err=>{console.error(err);process.exitCode=1;});

(async()=>{
 const editor=Object.create(run("OrbDeckEditor.prototype"));
 const scene={id:"test",name:"Test",slots:{}};
 editor.ws=async()=>({scenes:[scene],revision:"rev"});
 editor.open=(s,slot)=>{editor.draft=s;editor.selectedSlot=slot;};editor.render=()=>{};editor.status=()=>{};
 await editor.load("test",4);assert.equal(editor.selectedSlot,4);
 await editor.load("missing",4);assert.equal(editor.selectedSlot,1);assert.equal(editor.draft,null);
 await editor.load("test");assert.equal(editor.selectedSlot,1);
 console.log("Editor selection restoration tests passed.");
})().catch(err=>{console.error(err);process.exitCode=1;});


// Keep scene fields and HA selectors locked across save and reload.
(async()=>{
 const editor=Object.create(run("OrbDeckEditor.prototype")),attrs={};
 editor.content={inert:false,setAttribute:(k,v)=>{attrs[k]=v;}};
 editor.saveButton={disabled:false};editor.dirty=true;editor.busy=false;
 editor.draft={id:"test",name:"Office",slots:Object.fromEntries([1,2,3,4,5].map(i=>[i,{kind:"disabled"}]))};
 editor.revision="rev";editor.selectedSlot=3;
 editor.setSaveFeedback=()=>{};editor.status=()=>{};editor.render=()=>{};
 let error,resolveSave,rejectSave,resolveReload;
 editor.showSaveError=message=>{error=message;};
 editor.ws=type=>{
   assert.equal(type,"save");
   return new Promise((resolve,reject)=>{resolveSave=resolve;rejectSave=reject;});
 };
 editor.load=()=>new Promise(resolve=>{resolveReload=resolve;});
 const saving=editor.save();
 assert.equal(editor.content.inert,true);
 assert.equal(attrs["aria-busy"],"true");
 assert.equal(editor.saveButton.disabled,true);
 resolveSave({scene_id:"test"});
 // The editor executes in a separate VM realm; allow promise adoption to finish.
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(typeof resolveReload,"function");
 assert.equal(editor.content.inert,true);
 resolveReload(true);
 await saving;
 assert.equal(editor.content.inert,false);
 assert.equal(attrs["aria-busy"],"false");
 assert.equal(editor.saveButton.disabled,true);
 editor.dirty=true;
 const failed=editor.save();
 assert.equal(editor.content.inert,true);
 rejectSave(new Error("network failed"));
 await failed;
 assert.equal(error,"network failed");
 assert.equal(editor.content.inert,false);
 assert.equal(editor.busy,false);
 assert.equal(editor.dirty,true);
 assert.equal(editor.saveButton.disabled,false);
 console.log("Scene editor asynchronous save lock tests passed.");
})().catch(err=>{console.error(err);process.exitCode=1;});

(async()=>{
 const Preview=run("CalendarPreview"),preview=new Preview(),requests=[];
 const state={"calendar.test":{state:"off"}};
 const slot={kind:"calendar",entity_id:"calendar.test",calendar_view:"agenda",calendar_period:"today",label:""};
 const request=args=>new Promise(resolve=>requests.push({args,resolve}));
 const flush=()=>new Promise(resolve=>setImmediate(resolve));
 preview.update({1:slot,2:slot},state,request,()=>{},1000);
 await flush();
 assert.equal(requests.length,1);
 assert.equal(preview.display(slot,state["calendar.test"],"UTC").empty,"LOADING");
 const next={...slot,calendar_period:"tomorrow"};
 preview.update({1:next},state,request,()=>{},2000);
 await flush();
 assert.equal(requests.length,2);
 requests[0].resolve({kind:"sensor",label:"TODAY",value:"OLD"});
 requests[1].resolve({kind:"sensor",label:"TOMORROW",value:"FREE"});
 await flush();
 assert.equal(preview.display(next,state["calendar.test"],"UTC").value,"FREE");
 assert.equal(preview.display(slot,state["calendar.test"],"UTC").empty,"NO DATA");
 preview.update({1:next},{"calendar.test":{state:"unavailable"}},request,()=>{},3000);
 assert.equal(preview.display(next,{state:"unavailable"},"UTC").empty,"NO DATA");
 console.log("Calendar preview deduplication and stale response tests passed.");
})().catch(err=>{console.error(err);process.exitCode=1;});
assert.equal(run('KIND_NAMES.countdown'),"Countdown");
assert.equal(JSON.parse(run('sceneFile({name:"Countdown",slots:{"1":{kind:"countdown"}}})')).version,2);
assert.equal(run('countdownTarget("2026-12-18T13:02:30","Europe/Berlin")'),run('countdownTarget("2026-12-18T12:02:30Z","UTC")'));
for(const target of ["2026-03-29T02:30:00","2026-10-25T02:30:00","2026-02-30T00:00:00","2026-12-18T24:00","2026-12-18T00:00:00+00:99"]){
  assert.equal(run('countdownTarget('+JSON.stringify(target)+',"Europe/Berlin")'),null);
}
assert.deepEqual(json('countdownDisplay({countdown_source:"timer",entity_id:"timer.test"},{state:"paused",attributes:{friendly_name:"Test timer",remaining:"0:02:30"}},"UTC")'),{label:"TEST TIMER",value:"00:02:30",unit:"PAUSED",color:"#35d6ca"});
assert.equal(run('countdownDisplay({countdown_source:"timer"},{state:"idle"},"UTC").value'),"IDLE");
assert.equal(run('countdownDisplay({countdown_source:"timer"},{state:"active",attributes:{finishes_at:"2026-12-18T12:01:01Z"}},"UTC",new Date("2026-12-18T12:00:00Z")).value'),"00:01:01");
assert.equal(run('countdownDisplay({countdown_source:"target",countdown_target:"2026-12-18T11:00:00Z"},null,"UTC",new Date("2026-12-18T12:00:00Z")).value'),"DONE");
assert.equal(run('countdownDisplay({countdown_source:"duration",countdown_unit:"minutes"},{state:"1.5"},"UTC").value'),"00:01:30");
for(const invalid of ["NaN","-1","unknown","0xff","1_000",""]){
  assert.equal(run('countdownDisplay({countdown_source:"duration"},{state:'+JSON.stringify(invalid)+'},"UTC").empty'),"NO DATA");
}
for(const [seconds,expected] of [[0,"DONE"],[0.1,"00:00:01"],[86399,"23:59:59"],[86400,"1D 0H"],[999*86400+86399,"1000D"],[999999*86400,"999999D"],[1000000*86400,null]]){
  assert.equal(run('countdownFormat('+seconds+')'),expected);
}

(async()=>{
 const Preview=run("MdiPreview"),preview=new Preview(),requests=[];
 const slot={kind:"sensor",icon:"mdi:thermometer"},next={kind:"sensor",icon:"mdi:air-filter"};
 const request=name=>new Promise(resolve=>requests.push({name,resolve}));
 const flush=()=>new Promise(resolve=>setImmediate(resolve));
 preview.update({1:slot,2:slot},request,()=>{});
 await flush();assert.equal(requests.length,1);
 preview.update({1:next},request,()=>{});
 await flush();assert.equal(requests.length,2);
 const samples=Array.from(Buffer.from(mdiCatalog[next.icon],"base64"));
 requests[0].resolve({samples:Array(72).fill(255)});
 requests[1].resolve({samples});await flush();
 assert.deepEqual(Array.from(preview.mask(next)),samples);
 assert.equal(preview.mask(slot),null);
 preview.update({1:next},request,()=>{});await flush();assert.equal(requests.length,2);
 const missing={kind:"sensor",icon:"mdi:unknown-orbdeck-icon"};
 preview.update({1:missing},request,()=>{});await flush();
 requests[2].resolve({samples:null});await flush();
 assert.equal(preview.mask(missing),null);
 assert.ok(preview.hint(missing).includes("not in the included"));
 preview.update({1:missing},request,()=>{});await flush();assert.equal(requests.length,3);
 preview.clear();assert.equal(preview.entries.size,0);
 console.log("MDI preview cache, stale response and missing icon tests passed.");
})().catch(err=>{console.error(err);process.exitCode=1;});
