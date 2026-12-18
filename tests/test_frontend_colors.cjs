// Run with: node tests/test_frontend_colors.cjs
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const vm=require("node:vm");
const context=vm.createContext({HTMLElement:class {}, customElements:{get:()=>true}});
vm.runInContext(fs.readFileSync(path.join(__dirname,"../custom_components/orbdeck/frontend/editor.js"),"utf8"),context);
const result=vm.runInContext(`
  (() => {
    const colors=["#000000","#FFFFFF","#808080","#FF0000","#00FF00","#0000FF","#FF9562","#35D6CA","#142867","#FF0080"];
    return JSON.stringify(colors.map(hex=>[hex,rgbHex(hsvToRgb(rgbToHsv(colorArray(hex))))]));
  })()
`,context);
for(const [expected,actual] of JSON.parse(result))assert.equal(actual,expected);
assert.equal(vm.runInContext("rgbHex(hsvToRgb([0,1,128]))",context),"#800000");
assert.equal(vm.runInContext("rgbHex(hsvToRgb([360,1,255]))",context),"#FF0000");
for(const raw of ["67e878","#67E878","  #67e878 "])assert.equal(vm.runInContext("normalizeColorInput("+JSON.stringify(raw)+")",context),"#67E878");
for(const raw of ["#123","12345","1234567","##67e878","xyzxyz"])assert.equal(vm.runInContext("normalizeColorInput("+JSON.stringify(raw)+")",context),null);
console.log("Color conversion and HEX input tests passed.");
