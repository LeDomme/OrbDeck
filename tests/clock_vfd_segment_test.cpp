#include "../firmware/clock_vfd.h"
#include "../firmware/clock_vfd_segment.h"
#include <array>
#include <cassert>
using namespace orbdeck;
struct Raster {
  std::array<int,240*240> pixels{};
  void filled_rectangle(int x,int y,int w,int h,int color){
    assert(w>0 && h==1);
    for(int i=x;i<x+w;++i){
      assert(i>=0 && i<240 && y>=0 && y<240);
      assert((i-120)*(i-120)+(y-120)*(y-120)<=112*112);
      pixels[y*240+i]=color;
    }
  }
  int at(int x,int y)const{return pixels[y*240+x];}
};
int main(){
  static_assert(sizeof(VFD_ELECTRODES)/sizeof(VFD_ELECTRODES[0])==14);
  for(int digit=-1;digit<=10;++digit){
    Raster r;
    const auto mask=vfd_mask(digit,digit==10);
    draw_glass_vfd(r,mask,1,2,3,4,5);
    for(const auto &e:VFD_ELECTRODES){
      const int x=(e.x0+e.x1)/2,y=(e.y0+e.y1)/2;
      assert(r.at(x,y)==(e.mask?(e.mask&mask?5:1):2));
    }
    assert(r.at(120,20)==0);
    if(mask&1){
      assert(r.at(120,42)==5);
      assert(r.at(120,36)==4);
      assert(r.at(120,34)==3);
      assert(r.at(80,34)==0);
    }
  }
}
