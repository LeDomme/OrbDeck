#include "../firmware/scene_state.h"
#include <cassert>
#include <string>

using namespace orbdeck;
int main() {
  SceneState s;
  assert(s.resolve(4, 0).face == 4);
  assert(!s.set_override(std::string("Invalid"), 20, 0));
  assert(!s.set_override(std::string("Digital"), -1, 0));
  assert(s.set_override(std::string("Digital"), 10, 100));
  assert(s.resolve(4, 200).face == 1);
  assert(s.notify(std::string("druck"), 2, 300));
  assert(std::string(s.message(), 5) == "DRUCK");
  assert(s.resolve(4, 301).layer == SceneLayer::NOTIFICATION);
  assert(!s.notify(std::string("TOOLONG"), 2, 400));
  assert(s.resolve(4, 2300).face == 1);
  assert(s.resolve(3, 10100).face == 3);
  assert(s.set_override(std::string("Test Pattern"), 0, 10000));
  assert(s.resolve(4, 900000).face == 2);
  assert(s.notify(std::string("OK"), 2, 1000000));
  assert(std::string(s.message(), 5) == " OK  ");
  s.dismiss_notification();
  assert(s.resolve(4, 1000010).face == 2);
  s.clear_override();
  assert(s.resolve(4, 1000020).face == 4);
  assert(s.set_override(std::string("Digital"), 1, 0xffffff00u));
  assert(s.resolve(4, 0x00000010u).face == 1);
  assert(s.resolve(4, 0x000002e8u).face == 4);
  assert(s.notify(std::string("!"), 1, 10));
  assert(s.set_override(std::string("Digital"), 1, 10));
  s.clear_all();
  assert(s.resolve(4, 20).layer == SceneLayer::BASE);
  assert(!s.notify(std::string("     "), 1, 0));
  assert(!s.notify(std::string("OK"), 0, 0));
  assert(!s.notify(std::string("OK"), 301, 0));
  assert(!s.notify(std::string("A@"), 2, 0));
  // Override expires while hidden; no resurrection when notification ends.
  assert(s.set_override(std::string("Digital"), 1, 0));
  assert(s.notify(std::string("HELLO"), 2, 0));
  assert(s.resolve(4, 1500).face == NOTIFICATION_FACE);
  assert(s.resolve(3, 2000).face == 3);
}
