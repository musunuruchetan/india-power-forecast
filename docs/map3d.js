// India in 3D. A state's height shows its number, and its lights count the expected demand.
import * as THREE from "./vendor/three.js";
import { MW_PER_LIGHT, spread } from "./map.js";

const TALLEST = 120; // height of the highest state, on a map 1000 wide
const RISE = 1100; // milliseconds
const FLIGHT = 1300;
const HOME = { angle: -0.22, tilt: 0.6, distance: 2020, x: 0, y: 30, z: 45 };
const NEAREST = 300;
const FARTHEST = 3200;
const COLOR = {
  land: 0x1b242c, edge: 0x3b4954, side: 0x94591a, top: 0x1f1e1c, line: 0xd9963f,
  chosenSide: 0xffc56e, chosenTop: 0x5a4524, chosenLine: 0xffe6bd, quietSide: 0x55371a, quietLine: 0x8a632f, quietLight: 0xa8793a, light: 0xffb653, chosenLight: 0xfff0d6,
};

const color = (value) => new THREE.Color(value);
const ease = (share) => 1 - (1 - share) ** 3;
const glide = (share) => share * share * share * (share * (share * 6 - 15) + 10); // soft at both ends

function rings(text, width, height) {
  return text.split("Z").filter(Boolean).map((ring) =>
    ring.slice(1).split("L").map((pair) => {
      const [x, y] = pair.split(" ").map(Number);
      return new THREE.Vector2(x - width / 2, height / 2 - y);
    }),
  );
}

function inside(point, ring) {
  let odd = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [a, b] = [ring[i], ring[j]];
    if (a.y > point.y !== b.y > point.y && point.x < ((b.x - a.x) * (point.y - a.y)) / (b.y - a.y) + a.x) odd = !odd;
  }
  return odd;
}

// A ring that lies inside an earlier ring of the same state is a hole in it.
function shapes(all) {
  const found = [];
  for (const ring of all) {
    const outer = found.find((shape) => inside(ring[0], shape.ring));
    if (outer) outer.shape.holes.push(new THREE.Path(ring));
    else found.push({ ring, shape: new THREE.Shape(ring) });
  }
  return found.map(({ shape }) => shape);
}

function outline(all, material) {
  const points = all.flatMap((ring) => ring.flatMap((p, i) => [p, ring[(i + 1) % ring.length]]));
  return new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(points), material);
}

function dot() {
  const canvas = Object.assign(document.createElement("canvas"), { width: 32, height: 32 });
  const context = canvas.getContext("2d");
  context.fillStyle = "#fff";
  context.arc(16, 16, 14, 0, 7);
  context.fill();
  return new THREE.CanvasTexture(canvas);
}

function build(outlines, items) {
  const { width, height } = outlines;
  const flat = document.createElement("canvas").getContext("2d");
  const round = dot();
  const map = new THREE.Group();
  const states = [];
  for (const [name, text] of Object.entries(outlines.states)) {
    const all = rings(text, width, height);
    const item = items.find((i) => i.state === name);
    const solid = new THREE.ExtrudeGeometry(shapes(all), { depth: 1, bevelEnabled: false });
    if (!item) {
      const mesh = new THREE.Mesh(solid, new THREE.MeshLambertMaterial({ color: COLOR.land }));
      mesh.scale.z = 8;
      const line = outline(all, new THREE.LineBasicMaterial({ color: COLOR.edge }));
      line.position.z = 8.5;
      map.add(mesh, line);
      continue;
    }
    // The walls are dark at the ground and bright at the top, like light spilling over an edge.
    const at = solid.attributes.position;
    const shade = new Float32Array(at.count * 3);
    for (let i = 0; i < at.count; i++) color(at.getZ(i) > 0.5 ? 0xffffff : 0x1c150c).toArray(shade, i * 3);
    solid.setAttribute("color", new THREE.BufferAttribute(shade, 3));
    const top = new THREE.MeshLambertMaterial({ color: COLOR.top });
    const side = new THREE.MeshBasicMaterial({ color: COLOR.side, vertexColors: true });
    const mesh = new THREE.Mesh(solid, [top, side]);
    const line = outline(all, new THREE.LineBasicMaterial({ color: COLOR.line }));
    const { points } = spread(flat, { text, shape: new Path2D(text) }, Math.round(item.forecast / MW_PER_LIGHT), width, height);
    const lights = new THREE.Points(
      new THREE.BufferGeometry().setFromPoints(points.map(([x, y]) => new THREE.Vector3(x - width / 2, height / 2 - y, 0))),
      new THREE.PointsMaterial({ color: COLOR.light, size: 9, map: round, transparent: true, depthWrite: false }),
    );
    const area = new THREE.Box2().setFromPoints(all.reduce((a, b) => (b.length > a.length ? b : a)));
    mesh.name = name;
    map.add(mesh, line, lights);
    states.push({ name, item, mesh, line, lights, middle: area.getCenter(new THREE.Vector2()), size: area.getSize(new THREE.Vector2()), height: 1, from: 1, to: 1 });
  }
  map.rotation.x = -Math.PI / 2;
  return { map, states };
}

export function showMap3d(canvas, label, outlines, items, onPick) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  const scene = new THREE.Scene();
  const { map, states } = build(outlines, items);
  const sun = new THREE.DirectionalLight(0xffffff, 1.6);
  sun.position.set(-500, 900, 300);
  scene.add(map, sun, new THREE.AmbientLight(0xffffff, 1.4));

  const camera = new THREE.PerspectiveCamera(30, 1, 10, 8000);
  const controls = new THREE.OrbitControls(camera, canvas);
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  Object.assign(controls, {
    enableDamping: !still, enablePan: false, enableZoom: false, minPolarAngle: 0.05, maxPolarAngle: 1.35,
    minDistance: NEAREST, maxDistance: FARTHEST * 2, rotateSpeed: 0.6,
  });
  // Sideways drags turn the map. Up and down still scrolls the page on a phone.
  canvas.style.touchAction = "pan-y";

  let view = { ...HOME };
  let placed = false;
  let chosen = null;
  let hovered = null;
  let started = null;
  let waiting = false;
  let flight = null;
  const spot = new THREE.Vector3();

  function place({ angle, tilt, distance, x, y, z }) {
    controls.target.set(x, y, z);
    camera.position.setFromSphericalCoords(distance * fit(), tilt, angle).add(controls.target);
    camera.lookAt(controls.target);
  }
  // Narrow screens need more distance to show the whole country.
  const fit = () => Math.max(1, 1.02 / camera.aspect);
  function look() {
    const s = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
    return { angle: s.theta, tilt: s.phi, distance: s.radius / fit(), ...controls.target };
  }
  function fly(to, time = 500) {
    if (!placed) {
      view = to;
      return;
    }
    const limited = { ...to, distance: Math.min(FARTHEST, Math.max(NEAREST, to.distance)) };
    const from = look();
    // Long flights climb first, so that the country stays in view between two states.
    const climb = time === FLIGHT ? Math.hypot(limited.x - from.x, limited.z - from.z) * 0.9 : 0;
    if (still) place(limited);
    else flight = { from, to: limited, start: performance.now(), time, climb };
    draw();
  }

  function above(state) {
    const size = Math.max(state.size.x, state.size.y);
    return {
      // A slightly different side for east and west gives each state its own view.
      angle: state.middle.x / 1100, distance: size * 2.9 + 240,
      // Small states lie low between tall ones, so they are seen from almost straight above.
      tilt: size < 60 ? 0.08 : size < 160 ? 0.45 : 0.72,
      x: state.middle.x, y: state.to * 0.6, z: -state.middle.y,
    };
  }

  function draw() {
    if (waiting) return;
    waiting = true;
    requestAnimationFrame(frame);
  }

  function frame(now) {
    waiting = false;
    let moving = false;
    if (started !== null) {
      const share = still ? 1 : Math.min(1, (now - started) / RISE);
      for (const state of states) set(state, state.from + (state.to - state.from) * ease(share));
      if (share < 1) moving = true;
      else started = null;
    }
    if (flight) {
      const share = Math.min(1, Math.max(0, (now - flight.start) / flight.time));
      const at = glide(share);
      const view = {};
      for (const key of Object.keys(HOME)) view[key] = flight.from[key] + (flight.to[key] - flight.from[key]) * at;
      view.distance += flight.climb * Math.sin(Math.PI * at);
      place(view);
      if (share < 1) moving = true;
      else flight = null;
    }
    if (blend(now)) moving = true;
    if (controls.update()) moving = true;
    renderer.render(scene, camera);
    name();
    if (moving) draw();
  }

  function set(state, height) {
    state.height = height;
    state.mesh.scale.z = height;
    state.line.position.z = height + 0.5;
    state.lights.position.z = height + 1.5;
  }

  // Colours drift to their new values together with the camera.
  let blended = 0;
  function blend(now) {
    const pull = still ? 1 : 1 - Math.exp(-Math.min(50, now - blended) / 130);
    blended = now;
    let moving = false;
    for (const { name: own, mesh, line, lights } of states) {
      const on = own === chosen;
      const near = own === hovered;
      const goals = [
        [mesh.material[0].color, on ? COLOR.chosenTop : near ? 0x3a3226 : COLOR.top],
        [mesh.material[1].color, on ? COLOR.chosenSide : chosen ? COLOR.quietSide : COLOR.side],
        [line.material.color, on || near ? COLOR.chosenLine : chosen ? COLOR.quietLine : COLOR.line],
        [lights.material.color, on ? COLOR.chosenLight : chosen ? COLOR.quietLight : COLOR.light],
      ];
      for (const [have, want] of goals) {
        goal.set(want);
        if (Math.abs(have.r - goal.r) + Math.abs(have.g - goal.g) + Math.abs(have.b - goal.b) < 0.004) have.copy(goal);
        else {
          have.lerp(goal, pull);
          moving = true;
        }
      }
    }
    return moving;
  }
  const goal = new THREE.Color();

  function name() {
    const state = states.find((s) => s.name === (hovered ?? chosen));
    label.hidden = !state;
    if (!state) return;
    spot.set(state.middle.x, state.middle.y, state.height).applyMatrix4(map.matrixWorld).project(camera);
    label.textContent = state.name;
    label.style.transform =
      `translate(${((spot.x + 1) / 2) * canvas.clientWidth}px, ${((1 - spot.y) / 2) * canvas.clientHeight}px) translate(-50%, -150%)`;
  }

  const ray = new THREE.Raycaster();
  const meshes = states.map((s) => s.mesh);
  function hit(event) {
    const box = canvas.getBoundingClientRect();
    const at = new THREE.Vector2(((event.clientX - box.left) / box.width) * 2 - 1, 1 - ((event.clientY - box.top) / box.height) * 2);
    ray.setFromCamera(at, camera);
    return ray.intersectObjects(meshes)[0]?.object.name ?? null;
  }
  let pressed = null;
  canvas.addEventListener("pointerdown", (event) => {
    pressed = [event.clientX, event.clientY];
    flight = null;
  });
  canvas.addEventListener("pointermove", (event) => {
    if (event.pointerType === "touch" || event.buttons) return;
    const found = hit(event);
    canvas.style.cursor = found ? "pointer" : "grab";
    if (found === hovered) return;
    hovered = found;
    draw();
  });
  canvas.addEventListener("pointerleave", () => {
    hovered = null;
    draw();
  });
  canvas.addEventListener("click", (event) => {
    if (!pressed || Math.hypot(event.clientX - pressed[0], event.clientY - pressed[1]) > 6) return;
    const found = hit(event);
    if (found) onPick(found);
  });
  canvas.addEventListener("keydown", (event) => {
    const turn = { ArrowLeft: [-0.2, 0], ArrowRight: [0.2, 0], ArrowUp: [0, -0.12], ArrowDown: [0, 0.12] }[event.key];
    if (!turn) return;
    event.preventDefault();
    const now = flight?.to ?? look();
    fly({ ...now, angle: now.angle + turn[0], tilt: Math.min(1.35, Math.max(0.15, now.tilt + turn[1])) });
  });
  controls.addEventListener("change", draw);
  controls.addEventListener("start", draw);

  new ResizeObserver(() => {
    if (!canvas.clientWidth) return;
    if (placed) view = look();
    placed = true;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.setSize(canvas.clientWidth, canvas.clientHeight, false);
    camera.aspect = canvas.clientWidth / canvas.clientHeight;
    camera.updateProjectionMatrix();
    // The same view on the new screen shape. A flight that is under way goes on by itself.
    if (!flight) place(view);
    draw();
  }).observe(canvas);

  return {
    select(name) {
      chosen = name;
      fly(above(states.find((s) => s.name === name)), FLIGHT);
    },
    overview() {
      chosen = null;
      fly(HOME, FLIGHT);
    },
    // Sets what the heights show. The highest state always gets the same height.
    measure(value) {
      const most = Math.max(...states.map((s) => value(s.item)));
      for (const state of states) {
        state.from = state.height;
        state.to = Math.max(1, (value(state.item) / most) * TALLEST);
      }
      started = performance.now();
      draw();
    },
    zoom(factor) {
      const now = flight?.to ?? look();
      fly({ ...now, distance: now.distance * factor });
    },
  };
}
