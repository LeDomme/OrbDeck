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

  // The added clock select option does not collide with transient face IDs.
  for (int i = 0; i < 4; ++i) assert(base_face_from_index(i) == i + 1);
  assert(base_face_from_index(4) == DIGITAL_GLOW_FACE);
  assert(base_face_from_index(5) == VFD_FACE);
  assert(base_face_from_index(6) == RETRO_LED_FACE);
  assert(base_face_index(RETRO_LED_FACE) == 6);
  assert(base_face_from_index(7) == 4);
  assert(std::string(scene_name(RETRO_LED_FACE)) == "Retro LED");
  assert(base_face_index(0) == -1);
  assert(face_from_legacy_index(0) == 4);
  for (size_t i = 1; i <= 6; ++i)
    assert(face_from_legacy_index(i) == base_face_from_index(static_cast<int>(i - 1)));
  assert(face_from_legacy_index(7) == 4);
  assert(face_from_legacy_index(999) == 4);
  assert(!s.set_override(std::string("Nixie Info Orb"), 1, 1800));
  assert(base_face_index(9) == -1);
  assert(base_face_from_index(-1) == 4 && base_face_from_index(8) == 4);
  assert(base_face_index(NOTIFICATION_FACE) == -1);
  assert(base_face_index(WIDGET_FACE) == -1);
  assert(base_face_index(DIGITAL_GLOW_FACE) == 4);
  assert(base_face_index(VFD_FACE) == 5);
  assert(std::string(scene_name(DIGITAL_GLOW_FACE)) == "Digital Glow");
  assert(s.set_override(std::string("Digital Glow"), 1, 2000));
  assert(s.resolve(4, 2001).face == DIGITAL_GLOW_FACE);
  assert(std::string(scene_name(VFD_FACE)) == "VFD");
  assert(std::string(scene_name(NOTIFICATION_FACE)) == "Notification");
  assert(std::string(scene_name(WIDGET_FACE)) == "Widgets");
  assert(s.resolve(VFD_FACE, 3000).face == VFD_FACE);
  assert(s.resolve(NOTIFICATION_FACE, 3000).face == 4);
  assert(s.set_override(std::string("VFD"), 5, 4000));
  assert(s.resolve(4, 4001).face == VFD_FACE);
  assert(s.resolve(4, 9000).face == 4);
  assert(s.set_override(std::string("Widgets"), 5, 10000));
  assert(s.notify(std::string("TEST"), 1, 10000));
  assert(s.resolve(VFD_FACE, 10001).face == NOTIFICATION_FACE);
  assert(s.resolve(VFD_FACE, 11000).face == WIDGET_FACE);
  assert(s.resolve(VFD_FACE, 15000).face == VFD_FACE);
  assert(!s.set_override(std::string("VFD Matrix"), 1, 16000));
  assert(s.resolve(9, 17000).face == 4);
  assert(s.set_override(std::string("Retro LED"), 1, 18000));
  assert(s.resolve(4, 18001).face == RETRO_LED_FACE);
  assert(s.resolve(RETRO_LED_FACE, 19000).face == RETRO_LED_FACE);
}
