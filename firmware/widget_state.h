#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace orbdeck {

// Bounded volatile data; never persist live sensor values.
struct WidgetSlot {
  char label[11] = {};
  char value[9] = {};
  char unit[8] = {};
  uint32_t rgb = 0x35D6CA;
  int progress = -1;
  bool configured = false;
  bool fresh = false;
  uint32_t updated = 0;
  uint32_t ttl_ms = 0;
  uint32_t revision = 0;
};

// Internal single-byte glyph code, not a UTF-8 string.
inline constexpr unsigned char DEGREE_GLYPH = 0xB0;

template<size_t N, typename String>
inline bool copy_widget_text(char (&dst)[N], const String &src, bool allow_empty) {
  // Bound both input bytes and decoded glyph count. Only the degree sign
  // is currently supported outside ASCII (UTF-8 C2 B0).
  if (src.size() > 2 * (N - 1)) return false;
  size_t out = 0;
  bool visible = false;
  for (size_t i = 0; i < src.size(); ++i) {
    unsigned char ch = static_cast<unsigned char>(src[i]);
    if (ch == 0xC2 && i + 1 < src.size() &&
        static_cast<unsigned char>(src[i + 1]) == 0xB0) {
      ch = DEGREE_GLYPH;
      ++i;
    } else {
      if (ch >= 'a' && ch <= 'z') ch -= 'a' - 'A';
      if (!((ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9') ||
            ch == ' ' || ch == '.' || ch == ',' || ch == '%' || ch == '/' ||
            ch == '+' || ch == '-' || ch == '!' || ch == '?' || ch == ':'))
        return false;
    }
    if (out >= N - 1) return false;
    dst[out++] = static_cast<char>(ch);
    visible |= ch != ' ';
  }
  dst[out] = 0;
  return allow_empty || visible;
}

class WidgetState {
 public:
  template<typename String>
  bool set(int32_t slot, const String &label, const String &value, const String &unit,
           int32_t progress, const String &color, int32_t ttl_s, uint32_t now) {
    if (slot < 1 || slot > 5 || progress < -1 || progress > 100 ||
        ttl_s < 1 || ttl_s > 86400) return false;
    WidgetSlot next;
    if (!copy_widget_text(next.label, label, false) ||
        !copy_widget_text(next.value, value, false) ||
        !copy_widget_text(next.unit, unit, true)) return false;
    if (color == "teal") next.rgb = 0x35D6CA;
    else if (color == "green") next.rgb = 0x67E878;
    else if (color == "amber") next.rgb = 0xFFB030;
    else if (color == "red") next.rgb = 0xFF5252;
    else if (color == "blue") next.rgb = 0x62ACFF;
    else if (color == "white") next.rgb = 0xEEEEEE;
    else return false;
    auto &old = slots_[slot - 1];
    const bool same = old.configured && old.fresh &&
        std::strcmp(next.label, old.label) == 0 &&
        std::strcmp(next.value, old.value) == 0 &&
        std::strcmp(next.unit, old.unit) == 0 &&
        next.rgb == old.rgb && progress == old.progress;
    next.progress = progress;
    next.configured = next.fresh = true;
    next.updated = now;
    next.ttl_ms = uint32_t(ttl_s) * 1000u;
    next.revision = old.revision + (same ? 0u : 1u);
    old = next;
    return true;
  }
  bool clear(int32_t slot) {
    if (slot < 1 || slot > 5) return false;
    auto &old = slots_[slot - 1];
    if (old.configured) {
      const auto revision = old.revision + 1u;
      old = WidgetSlot{};
      old.revision = revision;
    }
    return true;
  }
  void expire(uint32_t now) {
    for (auto &slot : slots_) {
      if (slot.fresh && uint32_t(now - slot.updated) >= slot.ttl_ms) {
        slot.fresh = false;
        ++slot.revision;
      }
    }
  }
  const WidgetSlot &get(int index) const { return slots_[index]; }
 private:
  WidgetSlot slots_[5];
};

inline WidgetState &widget_state() {
  static WidgetState state;
  return state;
}
}  // namespace orbdeck
