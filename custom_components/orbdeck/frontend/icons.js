// Monochrome OrbDeck mark for HA's custom icon registry, 24 x 24 view box.
const ring = (x,y,r,w) => {
  const inner=r-w;
  return `M${x+r} ${y} A${r} ${r} 0 1 1 ${x-r} ${y} A${r} ${r} 0 1 1 ${x+r} ${y} Z M${x+inner} ${y} A${inner} ${inner} 0 1 0 ${x-inner} ${y} A${inner} ${inner} 0 1 0 ${x+inner} ${y} Z`;
};
const mark = [
  "M4.6 8.3 A8 8 0 0 1 19.4 8.3 L18.15 8.3 A6.8 6.8 0 0 0 5.85 8.3 Z",
  "M4.6 15.7 A8 8 0 0 0 19.4 15.7 L18.15 15.7 A6.8 6.8 0 0 1 5.85 15.7 Z",
  ...[3,7.5,12,16.5,21].map(x=>ring(x,12,2.1,1.05)),
].join(" ");
window.customIcons ??= {};
window.customIcons.orbdeck = {
  getIcon: async name => name==="logo"?{path:mark}:undefined,
  getIconList: async()=>[{name:"logo",keywords:["OrbDeck","orbs"]}],
};
