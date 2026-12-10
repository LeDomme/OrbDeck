#pragma once

#include <cstddef>
#include <cstdint>

namespace orbdeck {

// Keep internal render IDs stable; persisted preferences store these IDs.
inline constexpr int NOTIFICATION_FACE = 5;
inline constexpr int WIDGET_FACE = 6;
inline constexpr int DIGITAL_GLOW_FACE = 7;
inline constexpr int VFD_FACE = 8;
// Render ID 9 belonged to the removed VFD Matrix experiment; do not reuse it.
inline constexpr int RETRO_LED_FACE = 10;
inline constexpr const char *FACE_NAMES[] = {
    "Digital", "Test Pattern", "Nixie HD", "Nixie", "Digital Glow", "VFD", "Retro LED"
};
inline constexpr int FACE_COUNT = sizeof(FACE_NAMES) / sizeof(FACE_NAMES[0]);

// The visible select index and the stable render face are distinct.
inline constexpr int BASE_FACES[] = {1, 2, 3, 4, DIGITAL_GLOW_FACE, VFD_FACE, RETRO_LED_FACE};
// Versioned preference key: separate from the legacy ESPHome index preference.
inline constexpr uint32_t CLOCK_FACE_PREF_VERSION = 0x4F524231u;
inline constexpr int face_from_legacy_index(size_t index) {
  // Beta 14 and earlier: 0 was the removed original clock; 7 was VFD Matrix.
  return index >= 1 && index <= 6 ? BASE_FACES[index - 1] : 4;
}
static_assert(sizeof(BASE_FACES) / sizeof(BASE_FACES[0]) == FACE_COUNT);

inline constexpr int base_face_from_index(int index) {
  return index >= 0 && index < FACE_COUNT ? BASE_FACES[index] : 4;
}

inline constexpr int base_face_index(int face) {
  for (int i = 0; i < FACE_COUNT; ++i)
    if (BASE_FACES[i] == face) return i;
  return -1;
}

enum class SceneLayer : uint8_t { BASE, OVERRIDE, NOTIFICATION };

struct SceneChoice {
  int face;
  SceneLayer layer;
};

struct TimedLayer {
  bool active = false;
  uint32_t started = 0;
  uint32_t duration_ms = 0;

  void set(uint32_t now, uint32_t duration) {
    started = now;
    duration_ms = duration;
    active = true;
  }
  void clear() { active = false; }
  void expire(uint32_t now) {
    // Unsigned elapsed time is safe across the millis() rollover.
    if (active && duration_ms != 0 && uint32_t(now - started) >= duration_ms)
      clear();
  }
};

class SceneState {
 public:
  template<typename String>
  bool set_override(const String &name, int32_t timeout_s, uint32_t now) {
    if (timeout_s < 0 || timeout_s > 86400) return false;
    int face = -1;
    for (int i = 0; i < FACE_COUNT; ++i) {
      if (name == FACE_NAMES[i]) { face = BASE_FACES[i]; break; }
    }
    if (name == "Widgets") face = WIDGET_FACE;
    if (face < 0) return false;
    override_face_ = face;
    override_.set(now, uint32_t(timeout_s) * 1000u);
    return true;
  }

  template<typename String>
  bool notify(const String &message, int32_t timeout_s, uint32_t now) {
    if (message.size() == 0 || message.size() > 5 || timeout_s < 1 || timeout_s > 300)
      return false;
    char next[5] = {' ', ' ', ' ', ' ', ' '};
    const size_t start = (5 - message.size()) / 2;
    bool visible = false;
    for (size_t i = 0; i < message.size(); ++i) {
      char ch = message[i];
      if (ch >= 'a' && ch <= 'z') ch -= 'a' - 'A';
      if (!((ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9') ||
            ch == ' ' || ch == '!' || ch == '-' || ch == '?'))
        return false;
      if (ch != ' ') visible = true;
      next[start + i] = ch;
    }
    if (!visible) return false;
    for (int i = 0; i < 5; ++i) message_[i] = next[i];
    notification_.set(now, uint32_t(timeout_s) * 1000u);
    return true;
  }

  SceneChoice resolve(int base, uint32_t now) {
    override_.expire(now);
    notification_.expire(now);
    if (notification_.active) return {NOTIFICATION_FACE, SceneLayer::NOTIFICATION};
    if (override_.active) return {override_face_, SceneLayer::OVERRIDE};
    return {base_face_index(base) >= 0 ? base : 4, SceneLayer::BASE};
  }

  const char *message() const { return message_; }
  void clear_override() { override_.clear(); }
  void dismiss_notification() { notification_.clear(); }
  void clear_all() { clear_override(); dismiss_notification(); }

 private:
  TimedLayer override_;
  TimedLayer notification_;
  int override_face_ = 4;
  char message_[5] = {' ', ' ', ' ', ' ', ' '};
};

inline SceneState &scene_state() {
  static SceneState state;
  return state;
}
inline const char *scene_name(int face) {
  const int index = base_face_index(face);
  return face == NOTIFICATION_FACE ? "Notification" :
         face == WIDGET_FACE ? "Widgets" :
         index >= 0 ? FACE_NAMES[index] : "Unknown";
}
inline const char *layer_name(SceneLayer layer) {
  switch (layer) {
    case SceneLayer::NOTIFICATION: return "Notification";
    case SceneLayer::OVERRIDE: return "Override";
    default: return "Base";
  }
}
}  // namespace orbdeck
