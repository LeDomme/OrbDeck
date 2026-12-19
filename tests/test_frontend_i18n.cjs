const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const dir=path.join(__dirname,"../custom_components/orbdeck/frontend");
const source=fs.readFileSync(path.join(dir,"editor.js"),"utf8");
const {OrbDeckEditor,designerLanguage,translateMessage,dateDisplay}=new Function("HTMLElement","customElements",source+"\nreturn {OrbDeckEditor,designerLanguage,translateMessage,dateDisplay};")(class {},{get:()=>true});
const messages=language=>JSON.parse(fs.readFileSync(path.join(dir,"locales",language+".json"),"utf8"));
assert.equal(designerLanguage({locale:{language:"pt-BR"},config:{language:"de"}}),"en");
assert.equal(designerLanguage({locale:{language:"FR-ca"},language:"de"}),"fr");
assert.equal(designerLanguage({language:"de_DE"}),"de");
assert.equal(designerLanguage({config:{language:"de"}}),"en");
assert.equal(translateMessage({},"unknown {value}",{value:"{number}"}),"unknown {number}");
assert.equal(translateMessage({},"__proto__"),"__proto__");
const editor=Object.create(OrbDeckEditor.prototype);
editor._messages=messages("de");editor._language="de";
assert.equal(editor.tr("Scenes"),"Szenen");
assert.equal(editor.tr("Assigned to {devices}",{devices:"Scenes <b>"}),"Zugewiesen an Scenes <b>");
assert.equal(editor.displayValue(3.2),"3,2");
assert.equal(editor.errorText("invalid_widget_icon"),editor.tr("Select an OrbDeck symbol or an MDI icon from the included library (7.4.47)."));
const expected={en:"TUESDAY",de:"DIENSTAG",fr:"MARDI",es:"MARTES",it:"MARTEDI",nl:"DINSDAG",pl:"WTOREK"};
for(const [locale,weekday] of Object.entries(expected)){
  editor._messages=messages(locale);editor._language=locale;
  assert.equal(editor.tr("Scenes"),messages(locale).Scenes);
  assert.equal(dateDisplay({date_language:"auto"},"UTC",locale+"-XX",new Date("2026-12-01T12:00:00Z")).label,weekday);
}
async function checkRace(){
  // Delayed catalog responses may not overwrite a newer language.
  const e=Object.create(OrbDeckEditor.prototype);
  e._hass={locale:{language:"en"}};e._language="en";
  e.shadowRoot={querySelector:()=>null};e.view="scenes";
  let release;
  global.fetch=async url=>{
    assert.ok(url.startsWith("/orbdeck-editor-assets/locales/fr.json?"));
    return new Promise(resolve=>{release=()=>resolve({ok:true,json:async()=>messages("fr")});});
  };
  e._hass.locale.language="fr";
  const first=e.updateLanguage();
  e._hass.locale.language="en";await e.updateLanguage();release();await first;
  assert.equal(e._language,"en");assert.equal(e._languageLoading,null);
  e._hass.locale.language="fr";await e.updateLanguage();assert.equal(e._language,"fr");
  assert.equal(e.tr("Scenes"),"Scènes");
  // Deferring language changes while busy must not discard a draft.
  e.draft={id:"stable_scene",name:"Scenes"};e.busy=true;e._hass.locale.language="en";
  await e.updateLanguage();assert.equal(e._language,"fr");
  e.busy=false;e.applyLanguage();assert.equal(e._language,"en");assert.deepEqual(e.draft,{id:"stable_scene",name:"Scenes"});
}
checkRace().then(()=>console.log("Seven language catalogs, fallback, interpolation, date labels and locale races passed")).catch(error=>{console.error(error);process.exitCode=1;});
