#include "../firmware/clock_analog.h"
#include <cassert>
#include <cstdlib>
#include <string>

using namespace orbdeck;

int main() {
  static_assert(analog_sin(0)==0 && analog_sin(180)==1024 &&
                analog_sin(360)==0 && analog_sin(540)==-1024);
  static_assert(analog_point(0,100).x==120 && analog_point(0,100).y==20);
  static_assert(analog_point(180,100).x==220 && analog_point(180,100).y==120);
  static_assert(analog_point(360,100).x==120 && analog_point(360,100).y==220);
  static_assert(analog_point(540,100).x==20 && analog_point(540,100).y==120);
  static_assert(analog_time(false,12,0,0)==-1 && analog_time(true,24,0,0)==-1);
  static_assert(analog_time(true,23,59,59)==86399);
  static_assert(analog_hands(analog_time(true,3,30,15)).hour==210);
  static_assert(analog_hands(analog_time(true,3,30,15)).minute==363);
  static_assert(analog_hands(analog_time(true,3,30,15)).second==180);
  static_assert(analog_hands(analog_time(true,12,0,0)).hour==0);
  static_assert(analog_hands(-1).hour==-1);
  int offset=0;
  assert(parse_analog_offset(std::string("-18000"),offset) && offset==-18000);
  assert(parse_analog_offset(std::string("20700"),offset) && offset==20700);
  assert(!parse_analog_offset(std::string("86401"),offset));
  assert(!parse_analog_offset(std::string("12x"),offset));
  assert(!parse_analog_offset(std::string("-"),offset));
  assert(analog_local_time(-1,3600,true)==-1);
  assert(analog_local_time(86399,3600,true)==3599);
  assert(analog_local_time(0,-18000,true)==68400);
  for (int a=-720;a<1440;++a) {
    const auto p=analog_point(a,105);
    assert(p.x>=15 && p.x<=225 && p.y>=15 && p.y<=225);
    assert(analog_sin(a)==analog_sin(a+720));
    assert(analog_sin(a)==-analog_sin(a+360));
    const auto opposite=analog_point(a+360,105);
    assert(p.x+opposite.x==240 && p.y+opposite.y==240);
  }
  for (int t=0;t<86400;++t) {
    const auto h=analog_hands(t);
    assert(h.hour>=0 && h.hour<720 && h.minute>=0 && h.minute<720 && h.second>=0 && h.second<720);
    assert(analog_local_time(t,19800,true)==(t+19800)%86400);
    assert(analog_local_time(t,-18000,false)==((t-18000+86400)%86400)/60*60);
  }
}
