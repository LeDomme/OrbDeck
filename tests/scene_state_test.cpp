#include "../firmware/scene_state.h"
#include <cassert>
#include <string>

using namespace orbdeck;

// Model the minimal string API used by ESPHome StringRef without data(),
// null termination, iterators, or an implicit conversion to std::string.
struct TokenView {
  const char *ptr;
  size_t len;
  size_t size() const { return len; }
  char operator[](size_t i) const { assert(i < len); return ptr[i]; }
};

int main() {
  {
    char raw[33];
    for (int i = 0; i < 32; ++i) raw[i] = 'a';
    raw[32] = '!'; // deliberately not NUL-terminated
    const TokenView token{raw, 32};
    SceneState view;
    assert(!view.same_notification(token));
    assert(view.set_notification(token, 2, 100));
    assert(view.same_notification(token));
    assert(view.resolve(4, 101).face == NOTIFICATION_FACE);
    assert(!view.set_notification(TokenView{raw, 31}, 2, 200));
    assert(!view.set_notification(TokenView{raw, 33}, 2, 200));
    assert(view.same_notification(token));
    view.dismiss_notification();
    assert(view.set_notification(token, 2, 300));
    assert(view.resolve(4, 301).face == 4);
    raw[31] = 'b';
    assert(!view.same_notification(token));
    assert(view.set_notification(token, 2, 400));
    assert(view.same_notification(token));
    assert(view.resolve(4, 401).face == NOTIFICATION_FACE);
    assert(view.resolve(4, 2400).face == 4);
    view.clear_notification();
    assert(!view.same_notification(token));
  }
  const std::string token(32, 'a'), other_token(32, 'b');
  SceneState s;
  assert(s.resolve(4, 0).face == 4);
  assert(!s.set_override(std::string("Invalid"), 20, 0));
  assert(!s.set_override(std::string("Digital"), -1, 0));
  assert(s.set_override(std::string("Digital"), 10, 100));
  assert(s.resolve(4, 200).face == 1);
  assert(s.set_notification(token, 2, 300));
  assert(s.resolve(4, 301).layer == SceneLayer::NOTIFICATION);
  assert(!s.set_notification(std::string("TOOLONG"), 2, 400));
  assert(s.resolve(4, 2300).face == 1);
  assert(s.resolve(3, 10100).face == 3);
  assert(s.set_override(std::string("Test Pattern"), 0, 10000));
  assert(s.resolve(4, 900000).face == 2);
  assert(s.set_notification(other_token, 2, 1000000));
  s.dismiss_notification();
  assert(s.resolve(4, 1000010).face == 2);
  assert(s.set_notification(other_token, 2, 1000011));
  assert(s.resolve(4, 1000012).face == 2); // same-token heartbeat cannot resurrect local dismissal
  assert(s.set_notification(token, 2, 1000013));
  assert(s.resolve(4, 1000014).face == NOTIFICATION_FACE);
  s.clear_notification();
  s.clear_override();
  assert(s.resolve(4, 1000020).face == 4);
  assert(s.set_override(std::string("Digital"), 1, 0xffffff00u));
  assert(s.resolve(4, 0x00000010u).face == 1);
  assert(s.resolve(4, 0x000002e8u).face == 4);
  assert(s.set_notification(other_token, 1, 10));
  assert(s.set_override(std::string("Digital"), 1, 10));
  s.clear_all();
  assert(s.resolve(4, 20).layer == SceneLayer::BASE);
  assert(!s.set_notification(std::string(32, ' '), 1, 0));
  assert(!s.set_notification(token, 0, 0));
  assert(!s.set_notification(token, 31, 0));
  assert(!s.set_notification(std::string(32, 'g'), 2, 0));
  // Override expires while hidden; no resurrection when notification ends.
  assert(s.set_override(std::string("Digital"), 1, 0));
  assert(s.set_notification(token, 2, 0));
  assert(s.resolve(4, 1500).face == NOTIFICATION_FACE);
  assert(s.resolve(3, 2000).face == 3);

  SceneState lease;
  assert(lease.set_notification(token, 30, 0xffffff00u));
  assert(lease.resolve(4, 0x00000010u).face == NOTIFICATION_FACE);
  assert(lease.set_notification(token, 30, 0x00000020u));
  assert(lease.resolve(4, 0x00000020u + 29999u).face == NOTIFICATION_FACE);
  assert(lease.resolve(4, 0x00000020u + 30000u).face == 4);

  // Current menu indices differ from the stable render IDs.
  constexpr int expected_faces[] = {1, 3, 4, DIGITAL_GLOW_FACE, VFD_FACE, RETRO_LED_FACE, ANALOG_FACE};
  static_assert(FACE_COUNT == 7);
  for (int i = 0; i < FACE_COUNT; ++i) {
    assert(base_face_from_index(i) == expected_faces[i]);
    assert(base_face_index(expected_faces[i]) == i);
  }
  assert(base_face_index(DISPLAY_TEST_FACE) == -1);
  assert(base_face_from_index(6) == ANALOG_FACE);
  assert(base_face_from_index(7) == 4);
  assert(s.resolve(DISPLAY_TEST_FACE, 2000).face == 4);
  assert(std::string(scene_name(DISPLAY_TEST_FACE)) == "Test Pattern");
  assert(std::string(scene_name(RETRO_LED_FACE)) == "Retro LED");
  assert(base_face_index(0) == -1);
  constexpr int expected_legacy[] = {4, 1, 4, 3, 4, DIGITAL_GLOW_FACE, VFD_FACE, 4};
  for (size_t i = 0; i < 8; ++i)
    assert(face_from_legacy_index(i) == expected_legacy[i]);
  assert(face_from_legacy_index(999) == 4);
  assert(!s.set_override(std::string("Nixie Info Orb"), 1, 1800));
  assert(base_face_index(9) == -1);
  assert(base_face_from_index(-1) == 4 && base_face_from_index(8) == 4);
  assert(base_face_index(NOTIFICATION_FACE) == -1);
  assert(base_face_index(WIDGET_FACE) == -1);
  assert(base_face_index(DIGITAL_GLOW_FACE) == 3);
  assert(base_face_index(VFD_FACE) == 4);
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
  assert(s.set_notification(other_token, 1, 10000));
  assert(s.resolve(VFD_FACE, 10001).face == NOTIFICATION_FACE);
  assert(s.resolve(VFD_FACE, 11000).face == WIDGET_FACE);
  assert(s.resolve(VFD_FACE, 15000).face == VFD_FACE);
  assert(!s.set_override(std::string("VFD Matrix"), 1, 16000));
  assert(s.resolve(9, 17000).face == 4);
  assert(s.set_override(std::string("Retro LED"), 1, 18000));
  assert(s.resolve(4, 18001).face == RETRO_LED_FACE);
  assert(s.resolve(RETRO_LED_FACE, 19000).face == RETRO_LED_FACE);

  assert(std::string(scene_name(ANALOG_FACE)) == "Analog");
  assert(s.set_override(std::string("Analog"), 1, 20000));
  assert(s.resolve(4, 20001).face == ANALOG_FACE);
  assert(s.set_notification(token, 1, 20000));
  assert(s.resolve(ANALOG_FACE, 20001).face == NOTIFICATION_FACE);
  assert(s.resolve(ANALOG_FACE, 21000).face == ANALOG_FACE);

  // The diagnostic button uses a bounded override, including across rollover.
  SceneState diag;
  diag.show_display_test(1000);
  assert(diag.resolve(RETRO_LED_FACE, 1000).face == DISPLAY_TEST_FACE);
  assert(diag.resolve(RETRO_LED_FACE, 30999).layer == SceneLayer::OVERRIDE);
  assert(diag.resolve(RETRO_LED_FACE, 31000).face == RETRO_LED_FACE);
  diag.show_display_test(40000);
  assert(diag.set_notification(token, 2, 40001));
  assert(diag.resolve(4, 40002).face == NOTIFICATION_FACE);
  assert(diag.resolve(4, 42001).face == DISPLAY_TEST_FACE);
  diag.clear_override();
  assert(diag.resolve(4, 42002).face == 4);
  assert(diag.set_override(std::string("Widgets"), 0, 50000));
  diag.show_display_test(50001);
  assert(diag.resolve(4, 50002).face == DISPLAY_TEST_FACE);
  assert(diag.resolve(4, 80001).face == 4); // old override is not resurrected
  diag.show_display_test(0xffffff00u);
  diag.show_display_test(0x00000010u); // restart the timeout
  assert(diag.resolve(4, 0x00000020u).face == DISPLAY_TEST_FACE);
  assert(diag.resolve(4, 0x00000010u + 30000u).face == 4);
}
