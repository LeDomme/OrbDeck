#include "../firmware/widget_state.h"
#include "../firmware/scene_state.h"
#include <cassert>
#include <array>
#include <string>
#include <vector>
int main() {
  using namespace orbdeck;
  WidgetState w;
  auto set = [&](int slot, std::string label, std::string value, std::string unit,
                 int progress, std::string color, int ttl, uint32_t now) {
    return w.set(slot, label, value, unit, progress, color, ttl, now);
  };
  assert(!w.get(0).configured);
  assert(set(1,"Temp","21.5","C",-1,"teal",10,0));
  assert(std::string(w.get(0).label) == "TEMP");
  assert(w.get(0).fresh && w.get(0).revision == 1);
  assert(set(1,"Temp","21.5","C",-1,"teal",10,5000));
  assert(w.get(0).revision == 1);
  w.expire(10000);
  assert(w.get(0).fresh);
  w.expire(15000);
  assert(!w.get(0).fresh && w.get(0).revision == 2);
  assert(set(1,"Temp","21.5","C",-1,"teal",10,16000));
  assert(w.get(0).fresh && w.get(0).revision == 3);
  assert(!set(1,"TEMP","012345678","C",0,"teal",10,0));
  assert(!set(0,"TEMP","1","C",0,"teal",10,0));
  assert(!set(6,"TEMP","1","C",0,"teal",10,0));
  assert(!set(1,"TEMP","1","C",101,"teal",10,0));
  assert(!set(1,"TEMP","1","C",0,"purple",10,0));
  assert(!set(1,"TEMP","1","C",0,"teal",0,0));
  assert(w.get(0).revision == 3);
  assert(set(5,"PRINT","72","%",72,"green",1,0xffffff00u));
  w.expire(0x000002e8u);
  assert(!w.get(4).fresh);
  assert(w.clear(5));
  assert(!w.get(4).configured && w.get(4).revision == 3);
  assert(!w.clear(6));
  // Degree sign consumes one display cell, not two UTF-8 bytes.
  WidgetState degrees;
  const std::string deg = "\xC2\xB0";
  assert(degrees.set(1, std::string("TEMP"), std::string("21.5"), deg + "c",
                     -1, std::string("teal"), 10, 0));
  assert(static_cast<unsigned char>(degrees.get(0).unit[0]) == DEGREE_GLYPH);
  assert(std::string(degrees.get(0).unit + 1) == "C");
  assert(degrees.set(1, std::string("TEMP"), std::string("21.5"), deg + "C",
                     -1, std::string("teal"), 10, 1));
  assert(degrees.get(0).revision == 1);
  char unit[8] = {};
  assert(copy_widget_text(unit, deg + "123456", false));
  assert(std::strlen(unit) == 7);
  assert(!copy_widget_text(unit, deg + "1234567", false));
  assert(!copy_widget_text(unit, std::string("\xC2"), false));
  assert(!copy_widget_text(unit, std::string("\xB0"), false));
  assert(copy_widget_text(unit, std::string("äöüßµ²³"), false));
  assert(std::strlen(unit) == 7);
  assert(copy_widget_text(unit, std::string("CO₂"), false));
  assert(static_cast<unsigned char>(unit[2]) == SUBSCRIPT_TWO_GLYPH);
  assert(!copy_widget_text(unit, std::string("€"), false));
  char title[11] = {};
  assert(copy_widget_text(title, std::string("TESTEINTR…"), false));
  assert(std::strlen(title) == 10 && static_cast<unsigned char>(title[9]) == ELLIPSIS_GLYPH);
  assert(!copy_widget_text(title, std::string("1234567890…"), false));
  assert(!copy_widget_text(title, std::string("\xE2\x80"), false));
  WidgetState icons;
  for(int id=1; id<=12; ++id) {
    assert(icons.set_styled(1,std::string("icon"),std::string("TEMP"),std::string("21"),std::string("C"),id,std::string("teal"),60,0));
    assert(icons.get(0).kind == WidgetKind::ICON && icons.get(0).progress == id);
  }
  assert(!icons.set_styled(1,std::string("icon"),std::string("TEMP"),std::string("21"),std::string("C"),13,std::string("teal"),60,0));
  // MDI masks reuse bounded shared storage; transport rejects malformed payloads.
  WidgetState mdi;
  std::vector<int32_t> mask(MDI_ICON_BYTES, 0);
  mask[0] = 0x81; mask[1] = 0x80; mask[2] = 1; mask[71] = 1;
  auto update_mdi = [&](const std::vector<int32_t> &data, uint32_t now) {
    return mdi.set_mdi(1,std::string("TEMP"),std::string("21"),std::string("C"),
                       std::string("teal"),60,data,now);
  };
  assert(MDI_ICON_BYTES == 72 && MAX_GRAPH_SAMPLES == 32);
  assert(update_mdi(mask,0));
  assert(mdi.get(0).kind == WidgetKind::MDI_ICON && mdi.get(0).sample_count == 72);
  assert(mdi.get(0).samples[0] == 0x81 && mdi.get(0).samples[71] == 1);
  const auto mdi_revision = mdi.get(0).revision;
  assert(update_mdi(mask,1) && mdi.get(0).revision == mdi_revision);
  auto bad_mask = mask;
  bad_mask[7] = -1; assert(!update_mdi(bad_mask,2));
  bad_mask[7] = 256; assert(!update_mdi(bad_mask,2));
  bad_mask = mask; bad_mask.pop_back(); assert(!update_mdi(bad_mask,2));
  bad_mask = mask; bad_mask.push_back(1); assert(!update_mdi(bad_mask,2));
  assert(!update_mdi(std::vector<int32_t>(72,0),2));
  assert(mdi.get(0).revision == mdi_revision && mdi.get(0).samples[71] == 1);
  std::vector<std::array<int,4>> runs;
  for_each_mdi_run(mdi.get(0).samples,[&](int x,int y,int width,int height){runs.push_back({x,y,width,height});});
  const std::vector<std::array<int,4>> expected_runs = {
    {84,68,3,3},{105,68,6,3},{153,68,3,3},{153,137,3,3}
  };
  assert(runs == expected_runs);
  auto changed_mask = mask; changed_mask[71] = 2;
  assert(update_mdi(changed_mask,3) && mdi.get(0).revision == mdi_revision+1);
  // All five masks can be committed in one call. Mixed graph and MDI scenes
  // preserve bounds, and a bad last mask cannot partially publish changes.
  std::vector<std::string> mdi_kinds(5,"mdi_icon"), mdi_labels(5,"SENSOR"), mdi_values(5,"10"),
      mdi_units(5,"C"), mdi_colors(5,"teal");
  std::vector<int32_t> mdi_progress(5,-1), mdi_counts(5,72), mdi_samples;
  for(int i=0;i<5;++i) mdi_samples.insert(mdi_samples.end(),mask.begin(),mask.end());
  assert(mdi.set_scene(mdi_kinds,mdi_labels,mdi_values,mdi_units,mdi_colors,
                       mdi_progress,mdi_counts,mdi_samples,60,10));
  for (int i=0;i<5;++i) assert(mdi.get(i).kind == WidgetKind::MDI_ICON && mdi.get(i).samples[71] == 1);
  const auto atomic_rev = mdi.get(0).revision;
  mdi_labels[0] = "NEW"; mdi_samples.back() = 256;
  assert(!mdi.set_scene(mdi_kinds,mdi_labels,mdi_values,mdi_units,mdi_colors,
                        mdi_progress,mdi_counts,mdi_samples,60,11));
  assert(mdi.get(0).revision == atomic_rev && std::string(mdi.get(0).label) == "SENSOR");
  mdi_samples.back() = 1; mdi_progress[4] = 1;
  assert(!mdi.set_scene(mdi_kinds,mdi_labels,mdi_values,mdi_units,mdi_colors,
                        mdi_progress,mdi_counts,mdi_samples,60,11));
  mdi_progress[4] = -1; mdi_kinds[4] = "graph"; mdi_counts[4] = 2;
  mdi_samples.resize(4*72); mdi_samples.push_back(0); mdi_samples.push_back(100);
  assert(mdi.set_scene(mdi_kinds,mdi_labels,mdi_values,mdi_units,mdi_colors,
                       mdi_progress,mdi_counts,mdi_samples,60,12));
  assert(mdi.get(4).kind == WidgetKind::GRAPH && mdi.get(4).sample_count == 2);
  mdi_counts[4] = 33; mdi_samples.resize(4*72+33,0);
  assert(!mdi.set_scene(mdi_kinds,mdi_labels,mdi_values,mdi_units,mdi_colors,
                        mdi_progress,mdi_counts,mdi_samples,60,13));
  mdi.expire(60012); assert(!mdi.get(0).fresh && !mdi.get(4).fresh);
  assert(mdi.clear(1) && !mdi.get(0).configured);
  WidgetState large;
  assert(large.set_styled(1,std::string("large"),std::string("TEMP"),std::string("21"),std::string("C"),-1,std::string("teal"),60,0));
  assert(large.get(0).kind == WidgetKind::LARGE);
  assert(!large.set_styled(1,std::string("large"),std::string("TEMP"),std::string("21"),std::string("C"),0,std::string("teal"),60,0));
  WidgetState span;
  for (int i=1; i<=5; ++i)
    assert(span.set_styled(i,std::string("span_progress"),std::string("PRINT"),std::string("72%"),std::string(""),i*20,std::string("teal"),60,0));
  assert(span.get(2).kind == WidgetKind::SPAN_PROGRESS && span.get(2).progress == 60);
  assert(!span.set_styled(3,std::string("span_progress"),std::string("PRINT"),std::string("72%"),std::string(""),-1,std::string("teal"),60,0));
  WidgetState marquee;
  auto marquee_update = [&](int slot, std::string text, uint32_t now) {
    return marquee.set_styled(slot,std::string("marquee"),std::string("TEXT"),text,
                              std::string(""),-1,std::string("teal"),60,now);
  };
  auto window = [&](uint32_t now) {
    std::string text;
    for (int i=0; i<5; ++i) {
      auto frame = marquee.render_slot(i,now);
      text += frame.value[0] ? frame.value[0] : ' ';
    }
    return text;
  };
  for(int i=1;i<=5;++i) assert(marquee_update(i,"ABCDEF",1000));
  assert(window(1000) == "ABCDE");
  assert(window(1499) == "ABCDE");
  assert(window(1500) == "BCDEF");
  assert(window(4000) == "   AB");
  const auto marquee_rev = marquee.get(0).revision;
  for(int i=1;i<=5;++i) assert(marquee_update(i,"ABCDEF",4500));
  assert(marquee.get(0).revision == marquee_rev);
  assert(window(4500) == "  ABC");
  assert(!marquee_update(1,"SHORT",4500));
  assert(!marquee_update(1,std::string(33,'A'),4500));
  for(int i=1;i<=5;++i) assert(marquee_update(i,"NEW TEXT",5000));
  assert(window(5000) == "NEW T");
  marquee.expire(65000);
  assert(!marquee.render_slot(2,65000).fresh);
  assert(marquee.render_slot(0,65000).kind == WidgetKind::EMPTY);
  WidgetState formatted_marquee;
  auto formatted = [&](int slot, std::string message, int speed, uint32_t now) {
    return formatted_marquee.set_styled(slot,std::string("marquee"),std::string("TEXT"),message,
                                        std::string(""),speed,std::string("teal"),60,now);
  };
  auto formatted_window = [&](uint32_t now) {
    std::string result;
    for (int i=0;i<5;++i) {
      auto frame=formatted_marquee.render_slot(i,now);
      result += frame.value[0] ? frame.value[0] : ' ';
    }
    return result;
  };
  assert(!formatted(1,"A",3,1000));
  for (int i=1;i<=5;++i) assert(formatted(i,"A",0,1000));
  assert(formatted_window(1000)=="A    " && formatted_window(1999)=="A    " && formatted_window(2000)=="    A");
  const auto slow_revision=formatted_marquee.get(0).revision;
  for (int i=1;i<=5;++i) assert(formatted(i,"A",0,2000));
  assert(formatted_marquee.get(0).revision==slow_revision && formatted_window(2000)=="    A");
  for (int i=1;i<=5;++i) assert(formatted(i,"A",2,3000));
  assert(formatted_window(3000)=="A    " && formatted_window(3250)=="    A");
  assert(formatted_window(4250)=="A    ");
  WidgetState styles;
  auto styled = [&](std::string kind, int progress) {
    return styles.set_styled(1, kind, std::string("CO₂"), std::string("820"),
                            std::string("ppm"), progress, std::string("green"), 10, 0);
  };
  assert(styled("gauge", 50));
  assert(styles.get(0).kind == WidgetKind::GAUGE);
  assert(!styled("gauge", -1));
  assert(!styled("unknown", 50));
  assert(styles.get(0).revision == 1);
  assert(styled("progress", 50));
  assert(styles.get(0).revision == 2);
  assert(styled("status", -1));
  assert(styles.get(0).kind == WidgetKind::STATUS);
  WidgetState weather;
  auto weather_update = [&](int condition) {
    return weather.set_styled(1, std::string("weather"), std::string("RAIN"), std::string("-2.5"), std::string("°C"), condition, std::string("teal"), 10, 0);
  };
  for (int i = 0; i <= 14; ++i) assert(weather_update(i));
  assert(weather.get(0).kind == WidgetKind::WEATHER && weather.get(0).progress == 14);
  assert(!weather_update(-1) && !weather_update(15));
  auto graph = [&](std::vector<int> points) {
    return styles.set_graph(1, std::string("TEMP"), std::string("21.5"), std::string("°C"),
                            std::string("teal"), 10, points, 0);
  };
  assert(graph({0,50,100}));
  assert(styles.get(0).kind == WidgetKind::GRAPH);
  assert(styles.get(0).sample_count == 3 && styles.get(0).samples[2] == 100);
  auto rev = styles.get(0).revision;
  assert(graph({0,50,100}) && styles.get(0).revision == rev);
  assert(!graph({101,0}) && styles.get(0).revision == rev);
  assert(!graph({1}));
  assert(!graph(std::vector<int>(33,50)));
  assert(graph({0,51,100}) && styles.get(0).revision == rev+1);
  styles.expire(10000);
  assert(!styles.get(0).fresh);
  assert(styles.clear(1));
  assert(styles.get(0).sample_count == 0);
  WidgetState span_graph;
  const std::string graph_label = "TEMP", graph_value = "21", graph_unit = "C", graph_color = "teal";
  assert(span_graph.set_graph(1, graph_label, graph_value, graph_unit, graph_color, 60,
                              std::vector<int>{0,10,20,30,40,50,60}, 0, true));
  assert(span_graph.get(0).kind == WidgetKind::SPAN_GRAPH);
  assert(span_graph.get(0).sample_count == 7 && span_graph.get(0).samples[6] == 60);
  assert(!span_graph.set_graph(1, graph_label, graph_value, graph_unit, graph_color, 60,
                               std::vector<int>{0,101}, 0, true));
  assert(span_graph.get(0).samples[6] == 60);
  {
    std::vector<std::string> kinds(5,"span_graph"), labels(5,graph_label),
        values(5,graph_value), units(5,graph_unit), colors(5,graph_color);
    std::vector<int> progress(5,-1), counts(5,7), points(35,50);
    assert(span_graph.set_scene(kinds,labels,values,units,colors,progress,counts,points,60,1));
    for (int i=0;i<5;++i) {
      assert(span_graph.get(i).kind == WidgetKind::SPAN_GRAPH);
      assert(span_graph.get(i).sample_count == 7);
    }
    points[34] = 101;
    assert(!span_graph.set_scene(kinds,labels,values,units,colors,progress,counts,points,60,2));
    assert(span_graph.get(4).samples[6] == 50);
  }
  WidgetState single_text;
  auto text_update = [&](const std::string &message, int progress = -1, std::string unit = "") {
    return single_text.set_styled(2, std::string("text"), std::string("TEXT"), message,
                                  unit, progress, std::string("#123456"), 10, 0);
  };
  assert(text_update("DRUCK FERTIG"));
  assert(single_text.get(1).kind == WidgetKind::TEXT);
  assert(single_text.get(1).sample_count == 12);
  assert(single_text.get(1).rgb == 0x123456);
  const auto text_revision = single_text.get(1).revision;
  assert(text_update("DRUCK FERTIG") && single_text.get(1).revision == text_revision);
  assert(!text_update("") && !text_update(" ") && !text_update(std::string(33, 'A')));
  assert(!text_update("OK", 36) && !text_update("OK", -2) && !text_update("OK", -1, "W"));
  assert(single_text.get(1).revision == text_revision);
  assert(text_update("DRUCK FERTIG",17));
  assert(single_text.get(1).progress == 17 && single_text.get(1).revision == text_revision + 1);
  assert(text_update("DRUCK FERTIG",17) && single_text.get(1).revision == text_revision + 1);
  assert(text_update(std::string(32, 'A')));
  assert(single_text.get(1).sample_count == 32);
  assert(text_update("ÄÖÜ…"));
  assert(single_text.get(1).sample_count == 4 && single_text.get(1).samples[3] == ELLIPSIS_GLYPH);
  single_text.expire(10000);
  assert(!single_text.get(1).fresh);
  WidgetState clocks;
  const auto clock_update = [&](const std::string &offset, int seconds, uint32_t now) {
    return clocks.set_styled(1,std::string("analog"),std::string("NEPAL"),offset,
                             std::string(""),seconds,std::string("#123456"),60,now);
  };
  assert(clock_update("20700",0,100));
  assert(clocks.get(0).kind == WidgetKind::ANALOG);
  assert(clocks.get(0).progress == 0 && clocks.get(0).sample_count == 0);
  assert(std::string(clocks.get(0).value) == "20700");
  const auto clock_revision = clocks.get(0).revision;
  assert(clock_update("20700",0,200));
  assert(clocks.get(0).revision == clock_revision);
  assert(!clock_update("86401",0,300) && !clock_update("-1x",1,300) && !clock_update("0",2,300));
  assert(clocks.get(0).revision == clock_revision);
  assert(clock_update("-18000",1,400));
  assert(clocks.get(0).revision != clock_revision);
  clocks.expire(60400);
  assert(!clocks.get(0).fresh);
  WidgetState calendar;
  const auto set_layout = [&](const std::string &kind, const std::string &value, int progress) {
    return calendar.set_styled(1,kind,std::string("TODAY"),value,std::string(""),progress,
                               std::string("teal"),60,10);
  };
  assert(set_layout("agenda","09:00MEETING   15:30ZAHNARZT  01",-1));
  assert(calendar.get(0).kind==WidgetKind::AGENDA && calendar.get(0).sample_count==32);
  const auto agenda_revision=calendar.get(0).revision;
  assert(!set_layout("agenda","SHORT",-1));
  assert(!set_layout("agenda","09:00MEETING   15:30ZAHNARZT  XX",-1));
  assert(calendar.get(0).revision==agenda_revision);
  assert(set_layout("month","29/29",3));
  assert(calendar.get(0).kind==WidgetKind::MONTH && calendar.get(0).sample_count==0);
  assert(!set_layout("month","31/30",0));
  assert(!set_layout("month","01/27",0));
  assert(!set_layout("month","01/31",7));
  WidgetState extended;
  auto rgb = [&](std::string color) {
    return extended.set(1, std::string("TEMP"), std::string("12"), std::string("C"),
                        -1, color, 10, 0);
  };
  assert(rgb("#fF0080") && extended.get(0).rgb == 0xFF0080);
  assert(!rgb("#12345") && !rgb("#12345Z"));
  auto empty = [&](std::string mode, std::string text, uint32_t now) {
    return extended.set_empty(1, mode, text, 10, now);
  };
  assert(empty("blank", "", 0) && extended.get(0).kind == WidgetKind::EMPTY);
  assert(extended.get(0).value[0] == 0);
  auto empty_rev = extended.get(0).revision;
  assert(empty("blank", "", 1) && extended.get(0).revision == empty_rev);
  assert(empty("disabled", "", 2) && std::string(extended.get(0).value) == "DISABLED");
  assert(empty("custom", "Pause", 4) && std::string(extended.get(0).value) == "PAUSE");
  assert(!empty("custom", "", 5) && !empty("custom", "123456789", 5));
  extended.expire(10004);
  assert(!extended.get(0).fresh);
  assert(rgb("#000000") && extended.get(0).kind == WidgetKind::SENSOR);
  // A complete update keeps the old visible state on malformed input.
  WidgetState batch;
  std::vector<std::string> kinds{"sensor","empty:custom","graph","clear","progress"};
  std::vector<std::string> labels{"TEMP","","POWER","","LOAD"};
  std::vector<std::string> values{"20","WAIT","200","","75"};
  std::vector<std::string> units{"C","","W","","%"};
  std::vector<std::string> colors(5,"teal");
  std::vector<int> progress{-1,-1,-1,-1,75}, counts{0,0,3,0,0}, samples{0,50,100};
  assert(batch.set_scene(kinds,labels,values,units,colors,progress,counts,samples,60,10));
  assert(batch.get(0).configured && std::string(batch.get(1).value) == "WAIT");
  assert(batch.get(2).sample_count == 3 && !batch.get(3).configured);
  assert(batch.get(4).progress == 75);
  const auto original_revision = batch.get(0).revision;
  values[0] = "21";
  progress[4] = 101;
  assert(!batch.set_scene(kinds,labels,values,units,colors,progress,counts,samples,60,20));
  assert(std::string(batch.get(0).value) == "20" && batch.get(0).revision == original_revision);
  progress[4] = 75;
  assert(batch.set_scene(kinds,labels,values,units,colors,progress,counts,samples,60,30));
  assert(std::string(batch.get(0).value) == "21" && batch.get(0).revision == original_revision + 1);
  kinds[0] = "weather"; progress[0] = 5;
  assert(batch.set_scene(kinds,labels,values,units,colors,progress,counts,samples,60,35));
  assert(batch.get(0).kind == WidgetKind::WEATHER && batch.get(0).progress == 5);
  kinds[0] = "icon"; progress[0] = 12;
  assert(batch.set_scene(kinds,labels,values,units,colors,progress,counts,samples,60,36));
  assert(batch.get(0).kind == WidgetKind::ICON && batch.get(0).progress == 12);
  kinds[0] = "large"; progress[0] = -1;
  assert(batch.set_scene(kinds,labels,values,units,colors,progress,counts,samples,60,37));
  assert(batch.get(0).kind == WidgetKind::LARGE);
  samples.push_back(20);
  assert(!batch.set_scene(kinds,labels,values,units,colors,progress,counts,samples,60,40));
  // Atomic updates carry the format in the existing progress field, including
  // the notification bank (same WidgetState type); malformed codes roll back.
  samples.pop_back();
  kinds[0]="text"; labels[0]="TEXT"; values[0]="FORMATTED TEXT"; units[0]=""; progress[0]=21;
  assert(batch.set_scene(kinds,labels,values,units,colors,progress,counts,samples,60,41));
  const auto formatted_revision=batch.get(0).revision;
  assert(batch.get(0).kind==WidgetKind::TEXT && batch.get(0).progress==21);
  progress[0]=36;
  assert(!batch.set_scene(kinds,labels,values,units,colors,progress,counts,samples,60,42));
  assert(batch.get(0).revision==formatted_revision && batch.get(0).progress==21);
  kinds.assign(5,"marquee"); labels.assign(5,"TEXT"); values.assign(5,"OK"); units.assign(5,"");
  progress.assign(5,2); counts.assign(5,0); samples.clear();
  assert(batch.set_scene(kinds,labels,values,units,colors,progress,counts,samples,60,1000));
  assert(batch.render_slot(0,1000).value[0]=='O' && batch.render_slot(0,1250).value[0]=='K');
  progress[4]=3;
  assert(!batch.set_scene(kinds,labels,values,units,colors,progress,counts,samples,60,1300));
  assert(batch.render_slot(0,1250).value[0]=='K' && batch.get(4).progress==2);
  SceneState scene;
  assert(scene.set_override(std::string("Widgets"),30,0));
  assert(scene.resolve(4,0).face == WIDGET_FACE);
  assert(scene.set_notification(std::string(32, 'a'),2,1000));
  assert(scene.resolve(4,1500).face == NOTIFICATION_FACE);
  assert(scene.resolve(4,3000).face == WIDGET_FACE);
  assert(scene.resolve(4,30000).face == 4);
}
