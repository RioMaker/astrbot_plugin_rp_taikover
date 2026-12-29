const bridge = window.AstrBotPluginPage;
const $ = id => document.getElementById(id);
const seasons = {spring: "春", summer: "夏", autumn: "秋", winter: "冬"};
const names = new Map();
const narrow = window.matchMedia("(max-width: 790px)");
$("reply").open = !narrow.matches;
narrow.onchange = () => { $("reply").open = !narrow.matches; };
let data, draft, original, tab = "spring", followNow = true;
let busy = false, requestId = 0, editing = -1, pending;
let calendar, festivalYear = null;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS(svg.namespaceURI, "use");
  use.setAttribute("href", "#" + name);
  svg.setAttribute("aria-hidden", "true");
  svg.append(use);
  return svg;
}
function button(title, action, glyph) {
  const b = el("button", glyph ? null : title, glyph ? "icon" : "");
  b.type = "button";
  if (glyph) {
    b.append(icon(glyph));
    b.title = title;
    b.setAttribute("aria-label", title);
  }
  b.onclick = action;
  return b;
}
function art(key) {
  const cover = el("span", null, "art");
  cover.dataset.key = key;
  return cover;
}
function warn(message = "") {
  $("message").hidden = !message;
  $("message").textContent = message;
}
function confirmAction(question, detail, label, onYes) {
  $("question").textContent = question;
  $("detail").textContent = detail;
  $("yes").textContent = label;
  const dialog = $("confirm");
  dialog.returnValue = "";
  dialog.onclose = () => { if (dialog.returnValue === "yes") onYes(); };
  dialog.showModal();
}

const dirty = () => draft && JSON.stringify(draft) !== original;
function status(text) {
  const changed = dirty();
  $("status").textContent = text || (changed ? "未保存" : "");
  $("status").classList.toggle("dirty", Boolean(changed));
  $("save").disabled = busy || !changed;
  $("reload").disabled = busy;
  $("board").inert = busy;
}
async function sync(save = false) {
  if (busy) return;
  busy = true;
  requestId++;
  status(save ? "保存中…" : "正在载入…");
  let success = false;
  try {
    if (!bridge) throw Error("请从 AstrBot 侧栏打开「RP 主题」。");
    if (!data) {
      const context = await bridge.ready();
      const theme = ctx => document.documentElement.dataset.theme = ctx.isDark ? "dark" : "light";
      theme(context);
      bridge.onContext?.(theme);
    }
    data = save ? await bridge.apiPost("themes/save", {...draft, revision: data.revision})
                : await bridge.apiGet("themes");
    draft = {enabled: data.enabled, festival_enabled: data.festival_enabled, plan: data.plan};
    original = JSON.stringify(draft);
    names.clear();
    [...data.themes, ...data.festivals].forEach(t => names.set(t.key, t.name));
    warn(data.warning);
    $("board").hidden = false;
    $("enabled").checked = draft.enabled;
    $("festival-enabled").checked = draft.festival_enabled;
    $("global").textContent = "全局主题 · " + names.get(data.fallback);
    data.terms = data.current.terms;
    mode();
    showPublic();
    showSeasons();
    showEvents();
    if (!save) festivalYear = null;
    showFestivals(save && calendar ? calendar : data.current.calendar);
    if (!save || (followNow && !festivalYear)) {
      followNow = true;
      result(data.current);
    } else preview();
    success = true;
  } catch (err) {
    warn(err.message || "连接失败，请重新载入。");
  } finally {
    busy = false;
    status(success && save ? "已保存" : "");
  }
}
$("reload").onclick = () => dirty()
  ? confirmAction("重新载入设置？", "未保存的修改将丢失。", "重新载入", () => sync())
  : sync();
$("save").onclick = () => data.warning
  ? confirmAction("覆盖原来的安排？", data.warning, "覆盖并保存", () => sync(true))
  : sync(true);

function mode() {
  const sources = [];
  if (draft.enabled) sources.push("限时活动");
  if (draft.festival_enabled) sources.push("节日限定");
  if (draft.enabled) sources.push("四季主题");
  $("explain").textContent = sources.length
    ? [...sources, "全局主题"].join(" → ")
    : "默认出图使用全局主题。";
}
$("enabled").onchange = () => {
  draft.enabled = $("enabled").checked;
  mode();
  festivalSummary();
  changed();
};
$("festival-enabled").onchange = () => {
  draft.festival_enabled = $("festival-enabled").checked;
  mode();
  festivalSummary();
  changed();
};
function result(info) {
  if (info.terms.spring !== data.terms.spring) {
    data.terms = info.terms;
    showTabs();
  }
  if (followNow) $("when").value = info.when;
  if (calendar.year !== info.calendar.year) showFestivals(info.calendar);
  for (const item of $("festival-list").querySelectorAll("button")) {
    if (info.when.startsWith(item.dataset.day)) item.setAttribute("aria-current", "date");
    else item.removeAttribute("aria-current");
  }
  const origin = info.source === "event" ? draft.plan.events[info.event].name
    : info.source === "festival" ? "节日限定"
    : info.source === "season" ? seasons[info.season] + "季"
    : draft.enabled ? seasons[info.season] + "季沿用全局" : "全局";
  $("source").textContent = (followNow ? "默认出图" : "模拟默认出图") + " · 北京时间 · " + origin;
  $("outcome").textContent = (info.themes.length > 1 ? "随机 · " : "") + info.themes.map(k => names.get(k)).join("、");
  $("cover").dataset.key = info.themes[0];
  $("now").disabled = followNow;
  $("public-time").textContent = (followNow ? "当前" : "模拟") + " · " + info.when.replace("T", " ");
  $("public-count").textContent = "可选 " + info.public_themes.length + " 套";
  $("preview-gallery").disabled = !info.public_themes.length;
  $("public-reply").textContent = info.theme_list;
  for (const box of $("public").querySelectorAll(".tile input")) {
    box.parentElement.classList.toggle("available", info.public_themes.includes(box.value));
  }
}
async function preview() {
  const id = ++requestId;
  $("preview-gallery").disabled = true;
  const when = followNow ? null : $("when").value;
  $("now").disabled = followNow;
  try {
    if (!followNow && (!$("when").validity.valid || when === "")) throw Error("请选择有效的北京时间。");
    const info = await bridge.apiPost("themes/preview", {...draft, when, festival_year: festivalYear});
    if (id === requestId) result(info);
  } catch (err) {
    if (id !== requestId) return;
    $("source").textContent = "时间预览";
    $("outcome").textContent = err.message || "预览失败";
    $("cover").removeAttribute("data-key");
    $("public-time").textContent = "";
    $("public-count").textContent = "";
    $("public-reply").textContent = "暂时无法预览，请检查上方时间和设置。";
    for (const tile of $("public").querySelectorAll(".available")) tile.classList.remove("available");
  }
}
$("preview-gallery").onclick = async () => {
  const panel = el("div");
  panel.append(el("p", "正在生成汇总图…"));
  $("gallery-result").replaceChildren(panel);
  $("gallery-dialog").showModal();
  $("gallery-dialog").scrollTop = 0;
  try {
    const info = await bridge.apiPost("themes/preview", {
      ...draft, when: $("when").value, gallery: true,
    });
    if (!info.gallery) throw Error("当前没有可指定的主题。");
    const image = el("img");
    image.alt = info.theme_list;
    image.src = "data:image/jpeg;base64," + info.gallery;
    await image.decode();
    panel.replaceChildren(image);
  } catch (err) {
    panel.replaceChildren(el("p", err.message || "汇总图预览失败，请稍后重试。"));
  }
};
$("gallery-dialog").onclose = () => $("gallery-result").replaceChildren();
$("when").onchange = () => {
  followNow = false;
  festivalYear = Number($("when").value.slice(0, 4)) || null;
  preview();
};
$("now").onclick = () => { followNow = true; festivalYear = null; preview(); };
setInterval(() => {
  if (data && !busy && !document.hidden && followNow && document.activeElement !== $("when") && !data.warning) preview();
}, 60000);

function changed() {
  status();
  preview();
}
function gallery(target, selected, onChange, items) {
  // 季节页先展示本季主题，活动编辑器始终使用固定的四季顺序。
  const preferred = target === $("pool") ? seasons[tab] : "";
  const groups = [preferred, ...Object.values(seasons), "星", "默"];
  const order = items ?? [...data.themes].sort((a, b) =>
    groups.indexOf(a.code[0]) - groups.indexOf(b.code[0]));
  target.replaceChildren();
  for (const {key, code, name} of order) {
    const label = el("label", null, "tile");
    const box = el("input");
    box.type = "checkbox";
    box.value = key;
    box.checked = selected.includes(key);
    box.setAttribute("aria-label", name);
    box.onchange = () => {
      if (box.checked) selected.push(key);
      else selected.splice(selected.indexOf(key), 1);
      onChange();
    };
    const tick = el("span", null, "tick");
    tick.append(icon("check"));
    const caption = el("span", name, "caption");
    caption.append(el("code", code));
    label.append(art(key), box, tick, caption);
    target.append(label);
  }
}

function publicSummary() {
  const count = draft.plan.public_themes.length;
  $("selected-count").textContent = count + " / " + names.size + " 套";
  $("select-all").disabled = count === names.size;
  $("select-none").disabled = count === 0;
}
function showPublic() {
  const selected = draft.plan.public_themes;
  const update = () => { publicSummary(); changed(); };
  gallery($("public-regular"), selected, update, data.themes);
  gallery($("public-festivals"), selected, update, data.festivals);
  publicSummary();
}
function selectPublic(keys) {
  draft.plan.public_themes = keys;
  showPublic();
  changed();
}
$("select-all").onclick = () => selectPublic([...names.keys()]);
$("select-none").onclick = () => selectPublic([]);

function showTabs() {
  const wrap = $("term-tabs");
  wrap.replaceChildren();
  for (const [key, season] of Object.entries(seasons)) {
    const count = draft.plan.seasons[key].length;
    const term = data.terms[key];
    const b = button("", () => {
      tab = key;
      showSeasons();
      wrap.querySelector('[aria-pressed="true"]').focus({preventScroll: true});
    });
    b.className = "term";
    b.setAttribute("aria-pressed", String(key === tab));
    b.title = "立" + season + " · " + term + "（北京时间）";
    const stamp = el("span", null, "seal " + key);
    stamp.append(icon(key));
    const text = el("span");
    text.append(el("b", season + "季"), el("em", count ? count + " 套" : "全局"),
      el("small", "立" + season + " " + term.slice(5, 19).replace("-", "/")));
    b.append(stamp, text);
    wrap.append(b);
  }
  const count = draft.plan.seasons[tab].length;
  $("pool-title").textContent = seasons[tab] + "季主题 · " + (count ? "已选 " + count + " 套" : "沿用全局主题");
  $("clear").disabled = !count;
}
function showSeasons() {
  showTabs();
  gallery($("pool"), draft.plan.seasons[tab], () => { showTabs(); changed(); });
}
$("clear").onclick = () => { draft.plan.seasons[tab] = []; showSeasons(); changed(); };
for (const b of document.querySelectorAll("nav button")) {
  b.onclick = () => {
    for (const item of document.querySelectorAll("nav button")) {
      $(item.dataset.panel).hidden = b !== item;
      item.setAttribute("aria-pressed", String(item === b));
    }
  };
}

// 年份只用于预览。保存的内容只有总开关和勾选项，公历日期每年从后端重新计算。
for (let year = 1900; year <= 2100; year++) {
  $("festival-year").add(new Option(year + " 年", year));
}
$("festival-year").onchange = () => {
  festivalYear = Number($("festival-year").value);
  preview();
};
$("festival-all").onclick = () => {
  draft.plan.festivals = data.festivals.map(f => f.key);
  showFestivals(calendar);
  changed();
};
function festivalSummary() {
  const picked = draft.plan.festivals;
  const days = picked.reduce((n, key) => n + calendar.dates[key].length, 0);
  const active = "本年排期 " + days + " 天" + (draft.enabled ? "，限时活动优先。" : "。");
  $("festival-summary").textContent = "已勾选 " + picked.length + " 套 · " +
    (draft.festival_enabled ? active : "节日模式已关闭，保留各套选择。");
  $("festival-all").disabled = picked.length === data.festivals.length;
}
function showFestivals(schedule) {
  calendar = schedule;
  $("festival-year").value = calendar.year;
  $("festival-year-name").textContent = calendar.year + " · " + calendar.zodiac + "年";
  const list = $("festival-list");
  list.replaceChildren();
  for (const f of data.festivals) {
    const days = calendar.dates[f.key];
    const row = el("article", null, "festival");
    const thumb = art(f.key);
    const info = el("div", null, "festival-info");
    const name = el("strong", f.name);
    if (f.zodiac) name.append(el("span", f.zodiac + "年限定", "zodiac"));
    info.append(name, el("p", f.lunar + " · " + f.custom));
    const dates = el("div", null, "festival-days");
    for (const day of days) {
      const item = button(day.slice(5).replace("-", "/"), () => {
        $("when").value = day + "T12:00:00";
        $("when").onchange();
        $("when").focus({preventScroll: true});
        document.querySelector(".hero").scrollIntoView({block: "nearest"});
      });
      item.title = "预览 " + day + " 12:00";
      item.dataset.day = day;
      item.setAttribute("aria-label", item.title + " " + f.name);
      dates.append(item);
    }
    if (!days.length) dates.append(el("small", "非" + f.zodiac + "年 · 跳过"));
    dates.append(el("code", f.code));
    const label = el("label", null, "switch");
    const box = el("input");
    box.type = "checkbox";
    box.setAttribute("role", "switch");
    box.setAttribute("aria-label", "启用 " + f.name);
    box.checked = draft.plan.festivals.includes(f.key);
    box.onchange = () => {
      const selected = draft.plan.festivals;
      if (box.checked) selected.push(f.key);
      else selected.splice(selected.indexOf(f.key), 1);
      festivalSummary();
      changed();
    };
    label.append(box);
    row.append(thumb, info, dates, label);
    list.append(row);
  }
  festivalSummary();
}

function showEvents() {
  const list = $("rules"), events = draft.plan.events;
  $("count").textContent = events.length;
  list.replaceChildren();
  if (!events.length) {
    const empty = el("div", null, "empty");
    empty.append(icon("calendar"), el("h3", "还没有限时活动"),
      el("p", "可以为线下比赛指定几天，或让圣诞主题每年自动出现。"));
    list.append(empty);
  }
  events.forEach((rule, i) => {
    const row = el("article", null, "event");
    const info = el("div", null, "info");
    const annual = rule.repeat === "yearly";
    const repeat = annual ? "每年" : "仅本次";
    const end = annual && rule.start > rule.end ? "次年 " : "";
    const range = rule.start.replace("T", " ") + " 至 " + end + rule.end.replace("T", " ");
    const title = el("strong", (i + 1) + ". " + rule.name);
    if (!rule.enabled) title.append(el("span", " · 已暂停", "inactive"));
    info.append(title, el("p", repeat + " · " + range),
      el("small", rule.themes.map(k => names.get(k)).join("、")));
    const actions = el("div", null, "actions");
    const move = to => {
      events.splice(to, 0, ...events.splice(i, 1));
      showEvents();
      changed();
    };
    const up = button("上移", () => move(i - 1), "up");
    const down = button("下移", () => move(i + 1), "down");
    up.disabled = i === 0;
    down.disabled = i + 1 === events.length;
    const toggle = el("label", null, "switch");
    const box = el("input");
    box.type = "checkbox";
    box.setAttribute("role", "switch");
    box.setAttribute("aria-label", "启用 " + rule.name);
    box.checked = rule.enabled;
    box.onchange = () => { rule.enabled = box.checked; showEvents(); changed(); };
    toggle.append(box);
    const remove = button("删除", () => confirmAction("删除「" + rule.name + "」？",
      "保存设置后生效。", "删除", () => {
        events.splice(i, 1);
        showEvents();
        changed();
      }), "trash");
    actions.append(toggle, up, down, button("编辑", () => edit(i)), remove);
    row.append(art(rule.themes[0]), info, actions);
    list.append(row);
  });
}

const pad = n => String(n).padStart(2, "0");
function picker(label, count, current) {
  const select = el("select");
  select.setAttribute("aria-label", label);
  for (let i = 1; i <= count; i++) select.add(new Option(i + label.at(-1), pad(i)));
  select.value = pad(Math.min(count, Number(current)));
  return select;
}
function dates() {
  const annual = $("repeat").value === "yearly";
  $("dates").replaceChildren();
  for (const key of ["start", "end"]) {
    const text = key === "start" ? "开始" : "结束";
    const field = el("div"), line = el("div", null, "date-line");
    const [date, time] = pending[key].split("T");
    field.append(el("span", text + "时间", "date-title"), line);
    if (annual) {
      const m = picker(text + "月", 12, date.slice(-5,-3));
      m.id = key + "-month";
      line.append(m);
      const refill = day => {
        const count = new Date(2000, Number(m.value), 0).getDate();
        const d = picker(text + "日", count, day);
        d.id = key + "-day";
        if (line.children[1]) line.children[1].replaceWith(d);
        else line.append(d);
      };
      m.onchange = () => refill($(key + "-day").value);
      refill(date.slice(-2));
    } else {
      const input = el("input");
      input.type = "date";
      input.id = key + "-date";
      input.required = true;
      input.min = "1900-01-01";
      input.max = "2100-12-31";
      input.value = date;
      input.setAttribute("aria-label", text + "日期");
      if (key === "start") {
        input.onchange = () => {
          if ($("end-date").value < input.value) $("end-date").value = input.value;
        };
      }
      line.append(input);
    }
    const t = el("input");
    t.type = "time";
    t.id = key + "-time";
    t.required = true;
    t.value = time;
    t.setAttribute("aria-label", text + "时刻");
    line.append(t);
    $("dates").append(field);
  }
  $("range-tip").textContent = "按北京时间，包含结束的这一分钟。" +
    (annual ? "结束月日早于开始月日时，持续至次年。2 月 29 日仅在闰年出现。" : "");
}
function collectDates() {
  for (const key of ["start","end"]) {
    const value = $(key + "-date")?.value ?? $(key + "-month").value + "-" + $(key + "-day").value;
    pending[key] = value + "T" + $(key + "-time").value;
  }
}
$("repeat").onchange = () => {
  collectDates();
  const annual = $("repeat").value === "yearly";
  const year = Number(($("when").value || data.current.when).slice(0, 4));
  const cross = pending.end < pending.start;
  for (const key of ["start","end"]) {
    const md = pending[key].slice(-11);
    if (annual) pending[key] = md;
    else pending[key] = (year + Number(key === "end" && cross)) + "-" + md;
  }
  pending.repeat = $("repeat").value;
  dates();
};
function edit(index) {
  editing = index;
  const day = ($("when").value || data.current.when).slice(0, 10);
  pending = index < 0
    ? {name: "", enabled: true, repeat: "once", start: day + "T00:00", end: day + "T23:59", themes: []}
    : structuredClone(draft.plan.events[index]);
  $("name").value = pending.name;
  $("repeat").value = pending.repeat;
  $("edit-title").textContent = index < 0 ? "添加活动" : "编辑活动";
  $("error").textContent = "";
  dates();
  gallery($("choices"), pending.themes, () => { $("error").textContent = ""; });
  $("editor").showModal();
  $("editor").scrollTop = 0;
  $("name").focus();
}
$("add").onclick = () => edit(-1);
$("cancel").onclick = $("close-editor").onclick = () => $("editor").close();
$("event-form").onsubmit = async event => {
  event.preventDefault();
  collectDates();
  pending.name = $("name").value.trim();
  const next = structuredClone(draft);
  next.plan.events[editing < 0 ? next.plan.events.length : editing] = structuredClone(pending);
  $("apply").disabled = true;
  $("event-form").inert = true;
  try {
    await bridge.apiPost("themes/preview", next);
    if (!$("editor").open) return;
    draft = next;
    $("editor").close();
    showPublic();
    showSeasons();
    showEvents();
    changed();
  } catch (err) {
    $("error").textContent = err.message || "请检查活动设置。";
  } finally {
    $("apply").disabled = false;
    $("event-form").inert = false;
  }
};
sync();
