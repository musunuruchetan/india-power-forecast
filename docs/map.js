// The flat map, for browsers that cannot show the 3D one. Every light stands for the same amount of expected demand.
export const MW_PER_LIGHT = 50;
const SWITCH_ON = 1100; // milliseconds until all lights are on

// Points spread evenly over a state. Each new point falls into the largest gap left by the ones
// before, so any number of lights covers the whole state. (Martin Roberts' R2 sequence.) A small
// push, the same on every visit, hides the pattern that the sequence would show.
export function spread(context, path, count, width, height) {
  const points = [];
  let box = [width, height, 0, 0];
  for (const [, x, y] of path.text.matchAll(/(\d+) (\d+)/g)) {
    box = [Math.min(box[0], x), Math.min(box[1], y), Math.max(box[2], x), Math.max(box[3], y)];
  }
  const [left, top, right, bottom] = box;
  const push = 0.6 * Math.sqrt(((right - left) * (bottom - top)) / (2 * count));
  const chance = (n) => (Math.abs(Math.sin(n) * 43758.5453) % 1) - 0.5;
  for (let i = 1; points.length < count && i < count * 40; i++) {
    const x = left + ((i * 0.7548776662466927) % 1) * (right - left) + push * chance(i * 12.9898);
    const y = top + ((i * 0.5698402909980532) % 1) * (bottom - top) + push * chance(i * 78.233);
    if (context.isPointInPath(path.shape, x, y)) points.push([x, y]);
  }
  return { points, middle: [(left + right) / 2, (top + bottom) / 2] };
}

export function showMap(canvas, outlines, lights, onPick) {
  const context = canvas.getContext("2d");
  const { width, height } = outlines;
  const land = Object.entries(outlines.states).map(([name, text]) => ({ name, text, shape: new Path2D(text) }));
  const lit = lights.map(({ state, mw }) => {
    const path = land.find((l) => l.name === state);
    return { ...path, ...spread(context, path, Math.round(mw / MW_PER_LIGHT), width, height) };
  });
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let chosen = null;
  let hovered = null;
  let started = null;
  let scale = 1;
  let shift = 0;

  function paint(share) {
    const ratio = canvas.width / canvas.clientWidth;
    context.setTransform(1, 0, 0, 1, 0, 0);
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.setTransform(scale * ratio, 0, 0, scale * ratio, shift * ratio, 0);
    context.lineJoin = "round";
    context.lineWidth = 0.8 / scale;
    context.strokeStyle = "#35414b";
    context.fillStyle = "#151c23";
    for (const { shape } of land) {
      context.fill(shape);
      context.stroke(shape);
    }
    for (const state of lit) {
      const on = state.name === chosen;
      if (on || state.name === hovered) {
        context.fillStyle = on ? "#2b2a26" : "#1e262e";
        context.fill(state.shape);
        context.strokeStyle = on ? "#ffc56e" : "#6f7c87";
        context.lineWidth = 1.2 / scale;
        context.stroke(state.shape);
      }
      const size = ((on ? 1.25 : 1) * Math.min(1, 0.4 + scale * 0.85)) / scale;
      context.fillStyle = on ? "#ffe2b0" : "#e0a34c";
      context.beginPath();
      for (const [x, y] of state.points.slice(0, Math.ceil(state.points.length * share))) {
        context.moveTo(x + size, y);
        context.arc(x, y, size, 0, 7);
      }
      context.fill();
    }
  }

  function frame(now) {
    started ??= now;
    const share = still ? 1 : Math.min(1, (now - started) / SWITCH_ON);
    paint(1 - (1 - share) ** 3);
    if (share < 1) requestAnimationFrame(frame);
  }

  function stateAt(event) {
    const box = canvas.getBoundingClientRect();
    const x = (event.clientX - box.left - shift) / scale;
    const y = (event.clientY - box.top) / scale;
    // Delhi is too small to hit exactly, so anything within a fingertip of it counts.
    const reach = (event.pointerType === "touch" ? 16 : 8) / scale;
    const small = lit.find((s) => s.name === "Delhi" && Math.hypot(s.middle[0] - x, s.middle[1] - y) < reach);
    context.setTransform(1, 0, 0, 1, 0, 0);
    return small ?? lit.find((s) => context.isPointInPath(s.shape, x, y));
  }

  canvas.addEventListener("pointermove", (event) => {
    const name = stateAt(event)?.name ?? null;
    canvas.style.cursor = name ? "pointer" : "default";
    if (name === hovered || event.pointerType === "touch") return;
    hovered = name;
    paint(1);
  });
  canvas.addEventListener("pointerleave", () => {
    hovered = null;
    paint(1);
  });
  canvas.addEventListener("click", (event) => {
    const state = stateAt(event);
    if (state) onPick(state.name);
  });
  new ResizeObserver(() => {
    const ratio = Math.min(devicePixelRatio, 2);
    canvas.width = canvas.clientWidth * ratio;
    canvas.height = canvas.clientHeight * ratio;
    scale = Math.min(canvas.clientWidth / width, canvas.clientHeight / height);
    shift = (canvas.clientWidth - width * scale) / 2;
    requestAnimationFrame(frame);
  }).observe(canvas);

  return {
    select(name) {
      chosen = name;
      if (started !== null) paint(1);
    },
  };
}
