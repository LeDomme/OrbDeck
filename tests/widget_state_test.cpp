#include "../firmware/widget_state.h"
#include "../firmware/scene_state.h"
#include <cassert>
#include <string>
int main() {
  using namespace orbdeck;
  WidgetState w;
  auto set = [&](int slot, std::string label, std::string value, std::string unit,
                 int progress, std::string color, int ttl, uint32_t now) {
    return w.set(slot, label, value, unit, progress, color, ttl, now);
  };
  assert(!w.get(0).configured);
  assert(set(1,"Temp","21.5","C",-1,"teal",10,0));
  assert(std::string(w.get(0).label) == "TEMP");
  assert(w.get(0).fresh && w.get(0).revision == 1);
  assert(set(1,"Temp","21.5","C",-1,"teal",10,5000));
  assert(w.get(0).revision == 1);
  w.expire(10000);
  assert(w.get(0).fresh);
  w.expire(15000);
  assert(!w.get(0).fresh && w.get(0).revision == 2);
  assert(set(1,"Temp","21.5","C",-1,"teal",10,16000));
  assert(w.get(0).fresh && w.get(0).revision == 3);
  assert(!set(1,"TEMP","012345678","C",0,"teal",10,0));
  assert(!set(0,"TEMP","1","C",0,"teal",10,0));
  assert(!set(6,"TEMP","1","C",0,"teal",10,0));
  assert(!set(1,"TEMP","1","C",101,"teal",10,0));
  assert(!set(1,"TEMP","1","C",0,"purple",10,0));
  assert(!set(1,"TEMP","1","C",0,"teal",0,0));
  assert(w.get(0).revision == 3);
  assert(set(5,"PRINT","72","%",72,"green",1,0xffffff00u));
  w.expire(0x000002e8u);
  assert(!w.get(4).fresh);
  assert(w.clear(5));
  assert(!w.get(4).configured && w.get(4).revision == 3);
  assert(!w.clear(6));
  // Degree sign consumes one display cell, not two UTF-8 bytes.
  WidgetState degrees;
  const std::string deg = "\xC2\xB0";
  assert(degrees.set(1, std::string("TEMP"), std::string("21.5"), deg + "c",
                     -1, std::string("teal"), 10, 0));
  assert(static_cast<unsigned char>(degrees.get(0).unit[0]) == DEGREE_GLYPH);
  assert(std::string(degrees.get(0).unit + 1) == "C");
  assert(degrees.set(1, std::string("TEMP"), std::string("21.5"), deg + "C",
                     -1, std::string("teal"), 10, 1));
  assert(degrees.get(0).revision == 1);
  char unit[8] = {};
  assert(copy_widget_text(unit, deg + "123456", false));
  assert(std::strlen(unit) == 7);
  assert(!copy_widget_text(unit, deg + "1234567", false));
  assert(!copy_widget_text(unit, std::string("\xC2"), false));
  assert(!copy_widget_text(unit, std::string("\xB0"), false));
  assert(!copy_widget_text(unit, std::string("\xC3\xA4"), false));
  SceneState scene;
  assert(scene.set_override(std::string("Widgets"),30,0));
  assert(scene.resolve(4,0).face == WIDGET_FACE);
  assert(scene.notify(std::string("HELLO"),2,1000));
  assert(scene.resolve(4,1500).face == NOTIFICATION_FACE);
  assert(scene.resolve(4,3000).face == WIDGET_FACE);
  assert(scene.resolve(4,30000).face == 4);
}
