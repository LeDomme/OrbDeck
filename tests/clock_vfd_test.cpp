#include "../firmware/clock_vfd.h"
#include <array>
#include <cassert>

using namespace orbdeck;

// Record the exact geometry independently of ESPHome or a physical display.
struct Raster {
  std::array<int, 240*240> pixels{};
  void filled_rectangle(int x,int y,int w,int h,int color) {
    assert(w > 0 && h > 0);
    for (int dy=0;dy<h;++dy) for (int dx=0;dx<w;++dx) {
      const int px=x+dx, py=y+dy;
      assert(px>=0 && px<240 && py>=0 && py<240);
      assert((px-120)*(px-120)+(py-120)*(py-120)<=112*112);
      pixels[py*240+px]=color;
    }
  }
  int at(int x,int y) const { return pixels[y*240+x]; }
};

int main() {
  constexpr uint8_t expected[] = {0x3f,0x06,0x5b,0x4f,0x66,0x6d,0x7d,0x07,0x7f,0x6f};
  for (int n=0;n<10;++n) {
    Raster raster;
    assert(vfd_mask(n)==expected[n]);
    draw_vfd_segments(raster,vfd_mask(n),1,2,3,4);
    for(int i=0;i<7;++i) {
      const auto &bar=VFD_BARS[i];
      const bool lit=expected[n] & (1u<<i);
      assert(raster.at(bar.x+bar.w/2,bar.y+bar.h/2)==(lit?3:4));
      assert(raster.at(bar.x+bar.w/2,bar.y)==(lit?1:4));
      assert(raster.at(bar.x+bar.w/2,bar.y+2)==(lit?2:4));
      assert(raster.at(bar.x,bar.y)==0); // bevel
    }
    assert(raster.at(120,80)==0);
  }
  assert(vfd_mask(12,true)==0x40);
  assert(vfd_mask(-1)==0 && vfd_mask(13)==0);
}
