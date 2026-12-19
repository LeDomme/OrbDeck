#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <vector>
#include "clock_analog.h"

namespace orbdeck {

enum class WidgetKind : uint8_t { SENSOR, GAUGE, PROGRESS, STATUS, GRAPH, EMPTY, WEATHER, ICON, LARGE, SPAN_PROGRESS, MARQUEE, SPAN_GRAPH, TEXT, ANALOG, AGENDA, MONTH, MDI_ICON };
inline constexpr size_t MAX_GRAPH_SAMPLES = 32;
// Shared storage: a widget cannot display a graph, text and bitmap at once.
inline constexpr size_t MDI_ICON_SIZE = 24;
inline constexpr size_t MDI_ICON_BYTES = MDI_ICON_SIZE * MDI_ICON_SIZE / 8;
inline constexpr size_t MAX_WIDGET_DATA = MDI_ICON_BYTES;
// MDI: 24×24 MSB first. Emit horizontal runs in the safe sensor icon area.
template<typename Draw>
inline void for_each_mdi_run(const uint8_t *mask, Draw draw) {
  for (int y = 0; y < 24; ++y) {
    int x = 0;
    while (x < 24) {
      const auto lit = [&](int col) { return mask[y * 3 + col / 8] & (0x80u >> (col % 8)); };
      if (!lit(x)) { ++x; continue; }
      const int start = x++;
      while (x < 24 && lit(x)) ++x;
      draw(84 + 3*start, 68 + 3*y, 3*(x-start), 3);
    }
  }
}

inline constexpr uint32_t MARQUEE_STEP_MS = 500;
inline constexpr size_t MARQUEE_GAP = 3;
inline constexpr uint32_t marquee_step_ms(int format) {
  return format == 0 ? 1000u : format == 2 ? 250u : MARQUEE_STEP_MS;
}

// Bounded volatile data; never persist live sensor values.
struct WidgetSlot {
  char label[11] = {};
  char value[9] = {};
  char unit[8] = {};
  uint32_t rgb = 0x35D6CA;
  int progress = -1;
  WidgetKind kind = WidgetKind::SENSOR;
  uint8_t sample_count = 0;
  uint8_t samples[MAX_WIDGET_DATA] = {};
  bool configured = false;
  bool fresh = false;
  uint32_t updated = 0;
  uint32_t ttl_ms = 0;
  uint32_t revision = 0;
};

// Internal single-byte glyph codes (Latin-1 where possible).
inline constexpr unsigned char DEGREE_GLYPH = 0xB0;
inline constexpr unsigned char SUBSCRIPT_TWO_GLYPH = 0x80;
inline constexpr unsigned char ELLIPSIS_GLYPH = 0x81;

template<size_t N, typename String>
inline bool copy_widget_text(char (&dst)[N], const String &src, bool allow_empty) {
  if (src.size() > 3 * (N - 1)) return false;
  size_t out = 0;
  bool visible = false;
  for (size_t i = 0; i < src.size(); ++i) {
    unsigned char ch = static_cast<unsigned char>(src[i]);
    if ((ch == 0xC2 || ch == 0xC3 || ch == 0xCE) && i + 1 < src.size()) {
      const auto tail = static_cast<unsigned char>(src[++i]);
      if (ch == 0xC2 && (tail == 0xB0 || tail == 0xB2 || tail == 0xB3 || tail == 0xB5))
        ch = tail;
      else if (ch == 0xCE && tail == 0xBC) ch = 0xB5; // Greek mu
      else if (ch == 0xC3 && (tail == 0x84 || tail == 0xA4)) ch = 0xC4;
      else if (ch == 0xC3 && (tail == 0x96 || tail == 0xB6)) ch = 0xD6;
      else if (ch == 0xC3 && (tail == 0x9C || tail == 0xBC)) ch = 0xDC;
      else if (ch == 0xC3 && tail == 0x9F) ch = 0xDF;
      else return false;
    } else if (ch == 0xE2 && i + 2 < src.size() &&
               static_cast<unsigned char>(src[i+1]) == 0x82 &&
               static_cast<unsigned char>(src[i+2]) == 0x82) {
      ch = SUBSCRIPT_TWO_GLYPH;
      i += 2;
    } else if (ch == 0xE2 && i + 2 < src.size() &&
               static_cast<unsigned char>(src[i+1]) == 0x80 &&
               static_cast<unsigned char>(src[i+2]) == 0xA6) {
      ch = ELLIPSIS_GLYPH;
      i += 2;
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
    return set_impl(slot, label, value, unit, progress, color, ttl_s, now,
                    WidgetKind::SENSOR, nullptr, 0);
  }

  template<typename String>
  bool set_styled(int32_t slot, const String &kind, const String &label, const String &value,
                  const String &unit, int32_t progress, const String &color,
                  int32_t ttl_s, uint32_t now) {
    if (kind == "agenda") {
      char text[MAX_GRAPH_SAMPLES + 1] = {};
      if (progress != -1 || !unit.empty() || !copy_widget_text(text, value, false) ||
          std::strlen(text) != 32 || text[30] < '0' || text[30] > '9' ||
          text[31] < '0' || text[31] > '9') return false;
      return set_impl(slot, label, String("-"), unit, progress, color, ttl_s, now,
                      WidgetKind::AGENDA, reinterpret_cast<const uint8_t *>(text), 32);
    }
    if (kind == "month") {
      if (value.size() != 5 || value[2] != '/' || progress < 0 || progress > 6)
        return false;
      for (int i = 0; i < 5; ++i)
        if (i != 2 && (value[i] < '0' || value[i] > '9')) return false;
      int day = (value[0]-'0')*10 + value[1]-'0';
      int days = (value[3]-'0')*10 + value[4]-'0';
      if (days < 28 || days > 31 || day < 1 || day > days) return false;
      return set_impl(slot, label, value, unit, progress, color, ttl_s, now,
                      WidgetKind::MONTH, nullptr, 0);
    }
    if (kind == "analog") {
      int offset = 0;
      if ((progress != 0 && progress != 1) || !unit.empty() || !parse_analog_offset(value, offset))
        return false;
      return set_impl(slot, label, value, unit, progress, color, ttl_s, now,
                      WidgetKind::ANALOG, nullptr, 0);
    }
    if (kind == "text") {
      // Text is mutually exclusive with graph data. Reuse its glyph buffer.
      char text[MAX_GRAPH_SAMPLES + 1] = {};
      if (progress < -1 || progress > 35 || !unit.empty() || !copy_widget_text(text, value, false))
        return false;
      return set_impl(slot, label, String("-"), unit, progress, color, ttl_s, now,
                      WidgetKind::TEXT, reinterpret_cast<const uint8_t *>(text), std::strlen(text));
    }
    if (kind == "marquee") {
      // The graph buffer is unused by this kind and stores decoded glyphs.
      char text[MAX_GRAPH_SAMPLES + 1] = {};
      if (progress < -1 || progress > 2 || !unit.empty() || !copy_widget_text(text, value, false))
        return false;
      const size_t count = std::strlen(text);
      if ((progress == -1 && count <= 5) || slot < 1 || slot > 5) return false;
      const auto revision = slots_[slot - 1].revision;
      const bool ok = set_impl(slot, label, String("-"), unit, progress, color, ttl_s, now,
                               WidgetKind::MARQUEE,
                               reinterpret_cast<const uint8_t *>(text), count);
      // The first panel establishes the shared phase. A TTL refresh is not a restart.
      if (ok && slot == 1 && slots_[0].revision != revision) marquee_start_ = now;
      return ok;
    }
    WidgetKind type;
    if (kind == "sensor") type = WidgetKind::SENSOR;
    else if (kind == "gauge") type = WidgetKind::GAUGE;
    else if (kind == "progress") type = WidgetKind::PROGRESS;
    else if (kind == "status") type = WidgetKind::STATUS;
    else if (kind == "weather") type = WidgetKind::WEATHER;
    else if (kind == "icon") type = WidgetKind::ICON;
    else if (kind == "large") type = WidgetKind::LARGE;
    else if (kind == "span_progress") type = WidgetKind::SPAN_PROGRESS;
    else return false;
    if ((type == WidgetKind::GAUGE || type == WidgetKind::PROGRESS || type == WidgetKind::SPAN_PROGRESS) && progress < 0)
      return false;
    if (type == WidgetKind::WEATHER && (progress < 0 || progress > 14)) return false;
    if (type == WidgetKind::ICON && (progress < 1 || progress > 12)) return false;
    if (type == WidgetKind::LARGE && progress != -1) return false;
    return set_impl(slot, label, value, unit, progress, color, ttl_s, now, type, nullptr, 0);
  }

  template<typename String, typename Samples>
  bool set_mdi(int32_t slot, const String &label, const String &value, const String &unit,
               const String &color, int32_t ttl_s, const Samples &samples, uint32_t now) {
    if (samples.size() != MDI_ICON_BYTES) return false;
    uint8_t mask[MDI_ICON_BYTES] = {};
    bool visible = false;
    for (size_t i = 0; i < MDI_ICON_BYTES; ++i) {
      if (samples[i] < 0 || samples[i] > 255) return false;
      mask[i] = static_cast<uint8_t>(samples[i]);
      visible |= mask[i] != 0;
    }
    if (!visible) return false;
    return set_impl(slot, label, value, unit, -1, color, ttl_s, now,
                    WidgetKind::MDI_ICON, mask, MDI_ICON_BYTES);
  }

  template<typename String, typename Samples>
  bool set_graph(int32_t slot, const String &label, const String &value, const String &unit,
                 const String &color, int32_t ttl_s, const Samples &samples, uint32_t now, bool spanning = false) {
    if (samples.size() < 2 || samples.size() > MAX_GRAPH_SAMPLES) return false;
    uint8_t points[MAX_GRAPH_SAMPLES] = {};
    for (size_t i = 0; i < samples.size(); ++i) {
      if (samples[i] < 0 || samples[i] > 100) return false;
      points[i] = static_cast<uint8_t>(samples[i]);
    }
    return set_impl(slot, label, value, unit, -1, color, ttl_s, now,
                    spanning ? WidgetKind::SPAN_GRAPH : WidgetKind::GRAPH, points, samples.size());
  }

 private:
  template<typename String>
  bool set_impl(int32_t slot, const String &label, const String &value, const String &unit,
                int32_t progress, const String &color, int32_t ttl_s, uint32_t now,
                WidgetKind kind, const uint8_t *samples, size_t count) {
    if (count > MAX_WIDGET_DATA || slot < 1 || slot > 5 || progress < -1 || progress > 100 ||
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
    else if (color.size() == 7 && color[0] == '#') {
      next.rgb = 0;
      for (size_t i = 1; i < 7; ++i) {
        const char ch = color[i];
        const int digit = ch >= '0' && ch <= '9' ? ch - '0' :
                          ch >= 'A' && ch <= 'F' ? ch - 'A' + 10 :
                          ch >= 'a' && ch <= 'f' ? ch - 'a' + 10 : -1;
        if (digit < 0) return false;
        next.rgb = (next.rgb << 4) | static_cast<uint32_t>(digit);
      }
    } else return false;
    next.kind = kind;
    next.sample_count = static_cast<uint8_t>(count);
    if (count) std::memcpy(next.samples, samples, count);
    auto &old = slots_[slot - 1];
    const bool same = old.configured && old.fresh &&
        std::strcmp(next.label, old.label) == 0 &&
        std::strcmp(next.value, old.value) == 0 &&
        std::strcmp(next.unit, old.unit) == 0 &&
        next.rgb == old.rgb && progress == old.progress && next.kind == old.kind &&
        next.sample_count == old.sample_count &&
        std::memcmp(next.samples, old.samples, count) == 0;
    next.progress = progress;
    next.configured = next.fresh = true;
    next.updated = now;
    next.ttl_ms = uint32_t(ttl_s) * 1000u;
    next.revision = old.revision + (same ? 0u : 1u);
    old = next;
    return true;
  }
 public:
  // Empty slots are volatile; a blank value means black pixels.
  template<typename String>
  bool set_empty(int32_t slot, const String &mode, const String &text,
                 int32_t ttl_s, uint32_t now) {
    if (slot < 1 || slot > 5 || ttl_s < 1 || ttl_s > 86400) return false;
    WidgetSlot next;
    next.kind = WidgetKind::EMPTY;
    if (mode == "blank") {}
    else if (mode == "no_data") std::memcpy(next.value, "NO DATA", 8);
    else if (mode == "disabled") std::memcpy(next.value, "DISABLED", 9);
    else if (mode == "custom") {
      if (!copy_widget_text(next.value, text, false)) return false;
    } else return false;
    auto &old = slots_[slot - 1];
    const bool same = old.configured && old.fresh && old.kind == WidgetKind::EMPTY &&
        std::strcmp(next.value, old.value) == 0;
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
  // A full layout is validated against a copy, then published all at once.
  // Existing revisions are retained so unchanged panels need not redraw.
  template<typename Strings, typename Ints>
  bool set_scene(const Strings &kinds, const Strings &labels, const Strings &values,
                 const Strings &units, const Strings &colors, const Ints &progress,
                 const Ints &counts, const Ints &samples, int32_t ttl_s, uint32_t now) {
    if (kinds.size() != 5 || labels.size() != 5 || values.size() != 5 ||
        units.size() != 5 || colors.size() != 5 || progress.size() != 5 ||
        counts.size() != 5 || samples.size() > 5 * MAX_WIDGET_DATA ||
        ttl_s < 1 || ttl_s > 86400) return false;
    WidgetState next = *this;
    size_t offset = 0;
    for (size_t i = 0; i < 5; ++i) {
      const bool mdi = kinds[i] == "mdi_icon";
      const bool graph = kinds[i] == "graph" || kinds[i] == "span_graph";
      if (counts[i] < 0 || counts[i] > static_cast<int32_t>(mdi ? MDI_ICON_BYTES : MAX_GRAPH_SAMPLES)) return false;
      const auto count = static_cast<size_t>(counts[i]);
      if (offset + count > samples.size() || (!mdi && !graph && count != 0)) return false;
      if (mdi && (count != MDI_ICON_BYTES || progress[i] != -1)) return false;
      const int slot = static_cast<int>(i + 1);
      const auto &kind = kinds[i];
      bool ok;
      if (kind == "clear") ok = next.clear(slot);
      else if (kind.compare(0, 6, "empty:") == 0)
        ok = next.set_empty(slot, kind.substr(6), values[i], ttl_s, now);
      else if (mdi || graph) {
        std::vector<int32_t> points(samples.begin() + offset, samples.begin() + offset + count);
        ok = mdi ? next.set_mdi(slot, labels[i], values[i], units[i], colors[i], ttl_s, points, now)
                 : next.set_graph(slot, labels[i], values[i], units[i], colors[i], ttl_s, points, now, kind == "span_graph");
      } else {
        ok = next.set_styled(slot, kind, labels[i], values[i], units[i],
                             progress[i], colors[i], ttl_s, now);
      }
      if (!ok) return false;
      offset += count;
    }
    if (offset != samples.size()) return false;
    *this = next;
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
  void restart_marquee(uint32_t now) { marquee_start_ = now; }
  WidgetSlot render_slot(int index, uint32_t now) const {
    WidgetSlot frame = slots_[index];
    if (frame.kind != WidgetKind::MARQUEE) return frame;
    frame.kind = WidgetKind::LARGE;
    if (!frame.fresh) {
      // Only the center reports stale data; the remaining panels go black.
      if (index != 2) {
        frame.kind = WidgetKind::EMPTY;
        frame.fresh = true;
        frame.value[0] = 0;
      }
      return frame;
    }
    // A one-glyph always-scroll message needs four blank cells, not three.
    const size_t period = frame.sample_count == 1 ? 5 : frame.sample_count + MARQUEE_GAP;
    const size_t offset = (uint32_t(now - marquee_start_) / marquee_step_ms(frame.progress) + index) % period;
    const char glyph = offset < frame.sample_count
        ? static_cast<char>(frame.samples[offset]) : ' ';
    frame.value[0] = glyph == ' ' ? 0 : glyph;
    frame.value[1] = 0;
    if (!frame.value[0]) frame.kind = WidgetKind::EMPTY;
    return frame;
  }
 private:
  WidgetSlot slots_[5];
  uint32_t marquee_start_ = 0;
};

inline WidgetState &widget_state() {
  static WidgetState state;
  return state;
}
// Separate volatile widget bank: notifications never overwrite rotation data.
inline WidgetState &notification_widget_state() {
  static WidgetState state;
  return state;
}
}  // namespace orbdeck
