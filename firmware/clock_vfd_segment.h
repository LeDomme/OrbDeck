#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdlib>

namespace orbdeck {

// Numeric display using a 14-electrode face, including inactive diagonals.
// Outer bars follow the slightly slanted shape of vintage alphanumeric VFDs.
struct VfdElectrode { int x0,y0,x1,y1; uint8_t mask; };
inline constexpr VfdElectrode VFD_ELECTRODES[] = {
  {80,42,164,42,0x01}, {174,53,168,109,0x02},
  {166,131,160,187,0x04}, {68,198,152,198,0x08},
  {58,187,64,131,0x10}, {66,109,72,53,0x20},
  {75,120,112,120,0x40}, {120,120,159,120,0x40},
  {123,58,118,107,0}, {115,133,110,182,0},
  {87,59,105,107,0}, {151,59,132,107,0},
  {102,133,79,181,0}, {128,133,145,181,0}
};

struct VfdVertex { int x,y; };

// Fill a convex tapered electrode using horizontal scanlines. The endpoints
// are fixed; layered widths approximate phosphor bloom without a framebuffer.
template<typename Display, typename Color>
inline void draw_vfd_electrode(Display &d, const VfdElectrode &e, int halfwidth, Color color) {
  const int dx=e.x1-e.x0, dy=e.y1-e.y0;
  const int length=std::max(std::abs(dx),std::abs(dy));
  const int cap=std::min(9,length/4);
  const int tx=dx*cap/length, ty=dy*cap/length;
  const int nx=-dy*halfwidth/length, ny=dx*halfwidth/length;
  const VfdVertex p[] = {
    {e.x0,e.y0}, {e.x0+tx+nx,e.y0+ty+ny},
    {e.x1-tx+nx,e.y1-ty+ny}, {e.x1,e.y1},
    {e.x1-tx-nx,e.y1-ty-ny}, {e.x0+tx-nx,e.y0+ty-ny}
  };
  int ymin=p[0].y,ymax=p[0].y;
  for(const auto &v:p){ymin=std::min(ymin,v.y);ymax=std::max(ymax,v.y);}
  for(int y=ymin;y<ymax;++y){
    int lo=240,hi=-1;
    for(int i=0;i<6;++i){
      auto a=p[i],b=p[(i+1)%6];
      if(a.y>b.y)std::swap(a,b);
      if(y<a.y||y>=b.y)continue;
      const int x=a.x+(b.x-a.x)*(y-a.y)/(b.y-a.y);
      lo=std::min(lo,x);hi=std::max(hi,x);
    }
    if(hi>=lo)d.filled_rectangle(lo,y,hi-lo+1,1,color);
  }
}

template<typename Display, typename Color>
inline void draw_glass_vfd(Display &d,uint8_t mask,Color off,Color ghost,Color halo,Color glow,Color core){
  for(const auto &e:VFD_ELECTRODES)
    draw_vfd_electrode(d,e,e.mask?5:3,e.mask?off:ghost);
  for(const auto &e:VFD_ELECTRODES){
    if(!(e.mask&mask))continue;
    draw_vfd_electrode(d,e,9,halo);
    draw_vfd_electrode(d,e,6,glow);
    draw_vfd_electrode(d,e,4,core);
  }
}

}  // namespace orbdeck
