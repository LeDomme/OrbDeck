#pragma once

#include <cstddef>
#include <cstdint>

namespace orbdeck {

// Keep internal render IDs stable; persisted preferences store these IDs.
inline constexpr int DISPLAY_TEST_FACE = 2;
inline constexpr int DISPLAY_TEST_DURATION_S = 30;
inline constexpr int NOTIFICATION_FACE = 5;
inline constexpr int WIDGET_FACE = 6;
inline constexpr int DIGITAL_GLOW_FACE = 7;
inline constexpr int VFD_FACE = 8;
// Render ID 9 belonged to the removed VFD Matrix experiment; do not reuse it.
inline constexpr int RETRO_LED_FACE = 10;
// Render ID 11 was the beta 11 hybrid Analog experiment; do not reuse it.
inline constexpr const char *FACE_NAMES[] = {
    "Digital", "Nixie HD", "Nixie", "Digital Glow", "VFD", "Retro LED"
};
inline constexpr int FACE_COUNT = sizeof(FACE_NAMES) / sizeof(FACE_NAMES[0]);

// The visible select index and the stable render face are distinct.
inline constexpr int BASE_FACES[] = {1, 3, 4, DIGITAL_GLOW_FACE, VFD_FACE, RETRO_LED_FACE};
// Versioned preference key: separate from the legacy ESPHome index preference.
inline constexpr uint32_t CLOCK_FACE_PREF_VERSION = 0x4F524231u;
inline constexpr int face_from_legacy_index(size_t index) {
  // Beta 14 and earlier stored these exact menu positions, not current indices.
  // Removed original (0), Test Pattern (2), and VFD Matrix (7) fall back to Nixie.
  constexpr int legacy[] = {4, 1, 4, 3, 4, DIGITAL_GLOW_FACE, VFD_FACE, 4};
  return index < sizeof(legacy) / sizeof(legacy[0]) ? legacy[index] : 4;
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
    if (name == "Test Pattern") face = DISPLAY_TEST_FACE; // Legacy API compatibility.
    if (face < 0) return false;
    override_face_ = face;
    override_.set(now, uint32_t(timeout_s) * 1000u);
    return true;
  }

  // Reuse the existing volatile override slot, without changing the saved clock.
  void show_display_test(uint32_t now) {
    override_face_ = DISPLAY_TEST_FACE;
    override_.set(now, DISPLAY_TEST_DURATION_S * 1000u);
  }

  // Only HA arbitrates IDs, priorities and durations. This is a renewable,
  // bounded presentation lease for its currently winning notification.
  template<typename String>
  static bool valid_notification(const String &token, int32_t timeout_s) {
    if (token.size() != 32 || timeout_s < 1 || timeout_s > 30) return false;
    for (size_t i = 0; i < 32; ++i) {
      const char ch = token[i];
      if (!((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f'))) return false;
    }
    return true;
  }
  template<typename String>
  bool same_notification(const String &token) const {
    if (token.size() != 32 || notification_token_[0] == 0) return false;
    for (size_t i = 0; i < 32; ++i)
      if (token[i] != notification_token_[i]) return false;
    return true;
  }
  template<typename String>
  bool set_notification(const String &token, int32_t timeout_s, uint32_t now) {
    if (!valid_notification(token, timeout_s)) return false;
    if (!same_notification(token)) {
      // ESPHome StringRef supports indexed access but has no data() member.
      for (size_t i = 0; i < 32; ++i) notification_token_[i] = token[i];
      notification_token_[32] = 0;
      notification_suppressed_ = false;
    }
    if (!notification_suppressed_)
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

  void clear_override() { override_.clear(); }
  // Local physical dismissal suppresses renewals of the current presentation.
  void dismiss_notification() { notification_.clear(); notification_suppressed_ = true; }
  void clear_notification() {
    notification_.clear();
    notification_token_[0] = 0;
    notification_suppressed_ = false;
  }
  void clear_all() { clear_override(); dismiss_notification(); }

 private:
  TimedLayer override_;
  TimedLayer notification_;
  int override_face_ = 4;
  char notification_token_[33] = {};
  bool notification_suppressed_ = false;
};

inline SceneState &scene_state() {
  static SceneState state;
  return state;
}
inline const char *scene_name(int face) {
  const int index = base_face_index(face);
  return face == NOTIFICATION_FACE ? "Notification" :
         face == WIDGET_FACE ? "Widgets" :
         face == DISPLAY_TEST_FACE ? "Test Pattern" :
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
