import { showMap } from "./map.js";

const solid = await import("./map3d.js").catch((error) => console.warn("no 3D:", error));

const $ = (id) => document.getElementById(id);
const DAY = 86400000;
const time = (date) => Date.parse(`${date}T00:00:00Z`);
const say = (date, options) =>
  new Date(time(date)).toLocaleDateString("en-IN", { timeZone: "UTC", ...options });
const long = (date) => say(date, { weekday: "long", day: "numeric", month: "long" });
const short = (date) => say(date, { day: "numeric", month: "short" });
const gw = (mw) => `${(mw / 1000).toFixed(1)} GW`;
const percent = (value) => `${value.toFixed(1)}%`;
const mean = (values) => values.reduce((sum, value) => sum + value, 0) / values.length;

function row(cells, tag = "td") {
  const line = document.createElement("tr");
  for (const cell of cells) {
    const box = document.createElement(tag);
    if (cell instanceof Node) box.append(cell);
    else box.textContent = cell;
    if (typeof cell === "string" && /^[\d.]+( GW|%)?$/.test(cell)) box.className = "n";
    line.append(box);
  }
  return line;
}

function fill(table, head, rows) {
  const top = document.createElement("thead");
  top.append(row(head, "th"));
  [...top.rows[0].cells].forEach((cell, i) => {
    if (rows[0]?.cells[i].className === "n") cell.className = "n";
  });
  const body = document.createElement("tbody");
  body.append(...rows);
  table.replaceChildren(top, body);
}

function shape(name, attributes, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  if (text) node.textContent = text;
  return node;
}

// The likely range of one state, on a scale shared by all states: change from the newest day.
function strip(item, limit) {
  const x = (mw) => 100 + ((mw / item.newest_day - 1) / limit) * 96;
  const svg = shape("svg", { viewBox: "0 0 200 20", preserveAspectRatio: "none", "aria-hidden": true });
  const still = { "vector-effect": "non-scaling-stroke" };
  svg.append(
    shape("line", { class: "grid", x1: 100, x2: 100, y1: 0, y2: 20, ...still }),
    shape("line", { class: "likely", x1: x(item.low), x2: x(item.high), y1: 10, y2: 10, "stroke-width": 8, ...still }),
    shape("line", { x1: x(item.forecast), x2: x(item.forecast), y1: 3, y2: 17, stroke: "var(--forecast)", "stroke-width": 3, ...still }),
  );
  return svg;
}

// Four weeks of one state as a chart. `say` receives the text for the day under the pointer.
function draw(data, state, say) {
  const past = data.demand.filter((d) => d.state === state);
  const first = time(past[0].date);
  const guesses = data.forecasts.filter((f) => f.state === state && time(f.date) >= first);
  const last = Math.max(...[...past, ...guesses].map((d) => time(d.date)));
  const values = [...past.map((d) => d.peak_mw), ...guesses.flatMap((f) => [f.low, f.high])];
  const step = [500, 1000, 2000, 5000].find((s) => (Math.max(...values) - Math.min(...values)) / s < 5) ?? 10000;
  const low = Math.floor(Math.min(...values) / step) * step;
  const high = Math.ceil(Math.max(...values) / step) * step;
  const W = 460, H = 270, left = 44, right = W - 12, bottom = H - 26;
  const x = (t) => left + ((t - first) / (last - first)) * (right - left);
  const y = (mw) => bottom - ((mw - low) / (high - low || 1)) * (bottom - 12);
  const svg = shape("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Daily peak demand in ${state}` });
  for (let mw = low; mw <= high; mw += step) {
    svg.append(
      shape("line", { class: "grid", x1: left, x2: right, y1: y(mw), y2: y(mw) }),
      shape("text", { x: left - 8, y: y(mw) + 4, "text-anchor": "end" }, mw / 1000),
    );
  }
  svg.append(shape("text", { x: 0, y: H - 6 }, "GW"));
  for (let t = first; t <= last; t += 7 * DAY) {
    svg.append(shape("text", { x: x(t), y: H - 6, "text-anchor": t === first ? "start" : "middle" }, short(new Date(t).toISOString().slice(0, 10))));
  }
  for (const f of guesses) {
    const at = x(time(f.date));
    svg.append(shape("line", { class: "likely", "stroke-width": 8, x1: at, x2: at, y1: y(f.low), y2: y(f.high) }));
  }
  // A missing report leaves a gap in the line instead of a made-up connection.
  let path = "";
  past.forEach((d, i) => {
    const joined = i && time(d.date) - time(past[i - 1].date) === DAY;
    path += `${joined ? "L" : "M"}${x(time(d.date)).toFixed(1)},${y(d.peak_mw).toFixed(1)}`;
  });
  svg.append(shape("path", { class: "actual", d: path }));
  for (const f of guesses) svg.append(shape("circle", { class: "point", r: 5.5, cx: x(time(f.date)), cy: y(f.forecast) }));
  const cursor = shape("line", { class: "cursor", y1: 12, y2: bottom, visibility: "hidden" });
  svg.append(cursor);

  const newest = guesses.at(-1);
  const rest = newest
    ? `The last four weeks, and ${short(newest.date)} expected`
    : `The last four weeks, up to ${short(past.at(-1).date)}`;
  say(rest);
  svg.addEventListener("pointermove", (event) => {
    const box = svg.getBoundingClientRect();
    const at = ((event.clientX - box.left) / box.width) * W;
    const t = first + Math.round(((at - left) / (right - left)) * ((last - first) / DAY)) * DAY;
    const actual = past.find((d) => time(d.date) === t);
    const guess = guesses.find((f) => time(f.date) === t);
    if (!actual && !guess) return;
    const parts = [actual && `${gw(actual.peak_mw)} happened`, guess && `${gw(guess.forecast)} forecast`];
    say(`${short((actual ?? guess).date)}: ${parts.filter(Boolean).join(", ")}`);
    cursor.setAttribute("x1", x(t));
    cursor.setAttribute("x2", x(t));
    cursor.setAttribute("visibility", "visible");
  });
  svg.addEventListener("pointerleave", () => {
    cursor.setAttribute("visibility", "hidden");
    say(rest);
  });
  return svg;
}

// The 3D map, or the flat one where the browser cannot draw in 3D.
function makeMap(outlines, items, lights, onPick, onHome) {
  const flat = () => ({ ...showMap($("map"), outlines, lights, onPick), overview() { this.select(null); } });
  if (!solid || !items.length) return flat();
  let map;
  try {
    map = solid.showMap3d($("map"), $("label"), outlines, items, onPick);
  } catch (error) {
    console.warn("no 3D:", error);
    $("map").replaceWith($("map").cloneNode());
    return flat();
  }
  const views = {
    "by-peak": [(i) => i.forecast, "Height is the expected peak, and one light is 50 MW. Flat states are not forecast."],
    "by-doubt": [(i) => (i.high - i.low) / i.forecast, "Height is how wide the likely range is for the state's size. Taller means harder to predict."],
  };
  function show(chosen) {
    for (const id of Object.keys(views)) $(id).setAttribute("aria-pressed", id === chosen);
    $("map-note").textContent = views[chosen][1];
    map.measure(views[chosen][0]);
  }
  for (const id of Object.keys(views)) $(id).addEventListener("click", () => show(id));
  $("nearer").addEventListener("click", () => map.zoom(0.8));
  $("farther").addEventListener("click", () => map.zoom(1.25));
  $("home").addEventListener("click", onHome);
  $("tools").hidden = false;
  show("by-peak");
  return map;
}

// A round trip through the country, so that every flight between two states is short.
const TOUR = [
  "Punjab", "Haryana", "Delhi", "Uttar Pradesh", "West Bengal", "Andhra Pradesh", "Tamil Nadu",
  "Karnataka", "Telangana", "Maharashtra", "Madhya Pradesh", "Rajasthan", "Gujarat",
];

function element(tag, className, ...content) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...content);
  return node;
}

function compared(item) {
  const change = (item.forecast / item.newest_day - 1) * 100;
  if (Math.abs(change) < 0.5) return "About the same as on the newest reported day";
  return `${percent(Math.abs(change))} ${change > 0 ? "higher" : "lower"} than on the newest reported day`;
}

function panel(data, state, item) {
  const newest = data.demand.findLast((d) => d.state === state);
  const caption = element("figcaption", "");
  const chart = draw(data, state, (text) => { caption.textContent = text; });
  const box = element(
    "li", "panel",
    element("h2", "", state),
    element("p", "peak", gw(item?.forecast ?? newest.peak_mw)),
    element("p", "likely-text", item ? `Likely ${gw(item.low)} to ${gw(item.high)}` : `Reported for ${short(newest.date)}`),
    ...(item ? [element("p", "", compared(item))] : []),
    element("figure", "", caption, chart),
  );
  box.dataset.state = state;
  return box;
}

// The page tells one story: the step in the middle of the screen decides where the map looks.
function tell(steps, map) {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const narrow = matchMedia("(max-width: 760px)");
  let current;
  let target = null; // while the page scrolls to a chosen step, the steps in between are skipped
  let waiting = false;

  function show(step) {
    if (step === current) return;
    current = step;
    for (const other of steps) other.classList.toggle("on", other === step);
    if (step.dataset.state) map.select(step.dataset.state);
    else map.overview();
  }
  function look() {
    waiting = false;
    const line = innerHeight * (narrow.matches ? 0.75 : 0.5);
    const step = steps.findLast((s) => s.getBoundingClientRect().top <= line) ?? steps[0];
    if (target && step !== target) return;
    target = null;
    show(step);
  }
  addEventListener("scroll", () => {
    if (waiting) return;
    waiting = true;
    requestAnimationFrame(look);
  }, { passive: true });
  // The reader takes over again as soon as they scroll themselves.
  for (const kind of ["wheel", "touchmove", "keydown"]) addEventListener(kind, () => { target = null; }, { passive: true });
  look();

  return (step) => {
    target = step;
    show(step);
    const near = Math.abs(step.getBoundingClientRect().top) < innerHeight * 1.6;
    if (still || near) {
      step.scrollIntoView({ behavior: still ? "auto" : "smooth" });
      return;
    }
    // Far away: the text fades over while the map, which stays in place, flies there.
    const story = $("panels").parentElement;
    story.classList.add("turning");
    setTimeout(() => {
      step.scrollIntoView({ behavior: "instant" });
      story.classList.remove("turning");
    }, 220);
  };
}

function showStates(data, outlines) {
  const date = data.forecasts.at(-1)?.date;
  const items = data.forecasts.filter((f) => f.date === date).sort((a, b) => b.forecast - a.forecast);
  const newest = data.demand.filter((d) => d.date === data.demand.at(-1).date);
  const lights = items.length
    ? items.map((i) => ({ state: i.state, mw: i.forecast }))
    : newest.map((d) => ({ state: d.state, mw: d.peak_mw }));
  const panels = TOUR.filter((state) => lights.some((l) => l.state === state))
    .map((state) => panel(data, state, items.find((i) => i.state === state)));
  $("panels").replaceChildren(...panels);

  let go;
  const choose = (state) => go(panels.find((p) => p.dataset.state === state));
  const map = makeMap(outlines, items, lights, choose, () => go($("top")));
  go = tell([$("top"), ...panels], map);

  if (!items.length) {
    $("title").textContent = "The first forecast is on its way";
    $("intro").textContent = "The daily job has not saved a forecast yet.";
    $("all").hidden = true;
    return;
  }
  const change = items.reduce((s, i) => s + i.forecast, 0) / items.reduce((s, i) => s + i.newest_day, 0) - 1;
  const way = Math.abs(change) < 0.005 ? "about the same" : change > 0 ? "higher" : "lower";
  $("title").textContent = `${long(date).replace(/(\d+) /, "$1\u00a0")}: power demand looks ${way}`;
  $("intro").textContent =
    `Across 13 states, peaks are expected to be ${way === "about the same" ? way : `${percent(Math.abs(change) * 100)} ${way}`} ` +
    `${way === "about the same" ? "as" : "than"} on the newest reported day. Saved ` +
    `${new Date(items[0].made_at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}` +
    `${items[0].weather ? "." : ", without weather data, which was not available."}`;
  $("key").textContent = "The bar is the likely range and the mark is the forecast, compared with the newest reported day (centre line). Choose a state to see it on the map.";
  const limit = Math.max(...items.flatMap((i) => [i.low, i.high].map((v) => Math.abs(v / i.newest_day - 1))));
  fill($("states"), ["State", "Peak", "Likely range"], items.map((item) => {
    const line = row([element("button", "", item.state), gw(item.forecast), strip(item, limit)]);
    line.cells[2].className = "range";
    line.addEventListener("click", () => choose(item.state));
    return line;
  }));
}

function showScores(scores) {
  if (!scores.length) {
    $("score-note").textContent = "No forecast day is over yet. Each one is scored once Grid-India's report is out, usually the morning after.";
    return;
  }
  const days = [...new Set(scores.map((s) => s.date))].sort().reverse();
  const miss = (rows, method) => percent(mean(rows.map((s) => Math.abs(s[`${method}_miss`]))));
  const inside = (mean(scores.map((s) => Number(s.in_range))) * 100).toFixed(0);
  $("score-note").textContent =
    `Average miss over ${days.length} scored day${days.length === 1 ? "" : "s"}. ${inside}% of results fell in the likely range; the aim is 80%.` +
    (days.length < 30 ? " This is too few days to judge by." : "");
  const line = (name, rows) => row([name, miss(rows, "forecast"), miss(rows, "newest_day"), miss(rows, "last_week")]);
  fill(
    $("score"),
    ["Day", "This forecast", "Same as newest day", "Same as last week"],
    [line("All days", scores), ...days.slice(0, 14).map((d) => line(short(d), scores.filter((s) => s.date === d)))],
  );
}

function showTest(test) {
  if (!test) {
    $("test").hidden = true;
    return;
  }
  const plain = test.without_weather;
  const best = test.with_weather ?? plain;
  const full = (date) => say(date, { day: "numeric", month: "long", year: "numeric" });
  $("test-note").textContent =
    `A replay of ${best.days} days from ${full(test.start)} to ${full(test.end)}, using only what was known before each day. These are not live results.`;
  const methods = [
    ...(test.with_weather ? [["This forecast", best.forecast]] : []),
    ["This forecast without weather", plain.forecast],
    ["Same as newest day", best.newest_day],
    ["Same as last week", best.last_week],
  ];
  const worst = Math.max(...methods.map(([, miss]) => miss));
  fill($("test-table"), ["Method", "Average miss", ""], methods.map(([name, miss]) => {
    const bar = document.createElement("i");
    bar.style.width = `${(miss / worst) * 100}%`;
    if (name.startsWith("This")) bar.className = "ours";
    const line = row([name, percent(miss), bar]);
    line.cells[2].className = "bar";
    return line;
  }));
}

async function load(file) {
  const response = await fetch(file, { cache: "no-cache" });
  if (!response.ok) throw new Error(`${file}: ${response.status}`);
  return response.json();
}

try {
  const [data, outlines] = await Promise.all(["data.json", "map.json"].map(load));
  showStates(data, outlines);
  showScores(data.scores);
  showTest(data.backtest);
} catch (error) {
  console.error(error);
  $("title").textContent = "The forecast could not be loaded";
  $("intro").textContent = "Reload the page to try again.";
}
