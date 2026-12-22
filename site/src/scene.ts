/**
 * The top of the page: the bank from a painting of 1899 and, below it, the river at its real height.
 * The scale is metric: the line where the painting ends is 4.70 m, and the gauge marks are where they should be.
 */
import { FLOOD } from './river.ts';

const BOTTOM = 0.3;
const TOP_OF_GAUGE = 7.6;
/** Milliseconds that the water takes to reach a new level. */
const RISE = 1600;
const MUD: [number, number, number] = [122, 82, 38];
const CALM: [number, number, number] = [74, 86, 48];

export interface Scene {
  /** Vertical position, in CSS pixels, of a level in metres. */
  y: (level: number) => number;
  setLevel: (level: number) => void;
}

const load = (src: string) =>
  new Promise<HTMLImageElement>((done, fail) => {
    const image = new Image();
    image.onload = () => done(image);
    image.onerror = fail;
    image.src = src;
  });

/** The same number every time, so that the grass does not change place when the window does. */
const random = (i: number, n: number) => Math.abs(Math.sin(i * 12.9898 + n * 78.233) * 43758.5453) % 1;

/** Greener when low, brown in a flood, as the river is. */
export function waterColor(level: number): [number, number, number] {
  const share = Math.min(1, Math.max(0, (level - 2) / 3));
  return CALM.map((c, i) => Math.round(c + ((MUD[i] ?? c) - c) * share)) as [number, number, number];
}

function drawGauge(pen: CanvasRenderingContext2D, x: number, width: number, y: (level: number) => number) {
  const metre = y(0) - y(1);
  pen.fillStyle = '#f7f5ea';
  pen.fillRect(x, y(TOP_OF_GAUGE), width, y(BOTTOM) - y(TOP_OF_GAUGE));
  pen.fillStyle = 'rgba(22,30,18,.16)';
  pen.fillRect(x + width - 4, y(TOP_OF_GAUGE), 4, y(BOTTOM) - y(TOP_OF_GAUGE));
  pen.textAlign = 'right';
  pen.textBaseline = 'middle';
  for (let step = Math.ceil(BOTTOM * 20); step < TOP_OF_GAUGE * 20; step++) {
    const level = step / 20;
    // The blocks of a staff gauge: 5 cm of ink, 5 cm of white, and a change of side every half metre.
    if (step % 2 === 0) continue;
    const half = Math.floor(level * 2) % 2 === 0;
    pen.fillStyle = '#1a2416';
    pen.fillRect(half ? x : x + width * 0.3, y(level + 0.05), width * 0.3, metre * 0.05);
  }
  pen.font = `700 ${Math.round(width * 0.62)}px "Archivo Variable", sans-serif`;
  pen.fillStyle = '#c3271b';
  for (let level = 1; level < TOP_OF_GAUGE; level++) {
    pen.fillRect(x, y(level) - 1, width, 2);
    pen.fillText(String(level), x + width - 6, y(level) - width * 0.34);
  }
}

export async function startScene(stage: HTMLElement, canvas: HTMLCanvasElement, first: number): Promise<Scene> {
  const [bank, earth] = await Promise.all([load('/margem.webp'), load('/barranco.webp')]);
  await document.fonts.load('700 30px "Archivo Variable"').catch(() => undefined);
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  const pen = canvas.getContext('2d', { alpha: false });
  const back = document.createElement('canvas');
  const paint = back.getContext('2d', { alpha: false });
  if (!pen || !paint) throw new Error('no canvas');

  let width = 0;
  let height = 0;
  let edge = 0;
  let level = still.matches ? first : Math.max(1, first - 0.9);
  let goal = first;
  let origin = level;
  let moved = performance.now();
  const y = (value: number) => edge + ((FLOOD - value) * (height - edge)) / (FLOOD - BOTTOM);

  function resize() {
    const ratio = Math.min(devicePixelRatio || 1, 2);
    width = stage.clientWidth;
    height = stage.clientHeight;
    edge = Math.round(height * 0.54);
    for (const c of [canvas, back]) {
      c.width = width * ratio;
      c.height = height * ratio;
    }
    pen?.setTransform(ratio, 0, 0, ratio, 0, 0);
    if (!paint) return;
    paint.setTransform(ratio, 0, 0, ratio, 0, 0);
    const depth = height - edge;
    // The bank of earth: a texture made from a patch of the same painting, always wide enough to cover.
    const cover = Math.max(width / earth.width, depth / earth.height);
    paint.drawImage(earth, 0, edge, earth.width * cover, earth.height * cover);
    const shade = paint.createLinearGradient(0, edge, 0, height);
    shade.addColorStop(0, 'rgba(20,18,4,.62)');
    shade.addColorStop(0.12, 'rgba(34,24,8,.3)');
    shade.addColorStop(0.6, 'rgba(30,20,6,.6)');
    paint.fillStyle = shade;
    paint.fillRect(0, edge, width, depth);
    const scale = Math.max(width / bank.width, edge / bank.height);
    const w = bank.width * scale;
    const h = bank.height * scale;
    paint.drawImage(bank, (width - w) * 0.42, edge - h, w, h);
    // Grass hanging over the edge: slivers of the painting pulled down, each to its own length.
    const left = (width - w) * 0.42;
    for (let at = 0; at < width; at += 2) {
      const clump = Math.sin(at * 0.019) + Math.sin(at * 0.0071 + 2) + Math.sin(at * 0.083);
      const hang = 5 + random(at, 1) ** 3 * 26 + Math.max(0, clump) * 7;
      paint.globalAlpha = 0.55 + random(at, 2) * 0.45;
      paint.drawImage(bank, (at - left) / scale, bank.height - 30, 2 / scale, 30, at, edge - 2, 2.6, hang);
    }
    paint.globalAlpha = 1;
    const staff = width < 720 ? 40 : 58;
    const x = Math.round(width < 720 ? width - staff - 18 : width * 0.7);
    drawGauge(paint, x, staff, y);
    stage.style.setProperty('--gauge-x', `${x}px`);
    stage.style.setProperty('--gauge-w', `${staff}px`);
    stage.dispatchEvent(new CustomEvent('scale'));
  }

  const strokes = Array.from({ length: 90 }, (_, i) => {
    return {
      x: random(i, 1),
      y: random(i, 2) ** 1.6,
      long: 0.03 + random(i, 3) * 0.09,
      speed: 0.4 + random(i, 4) * 0.8,
    };
  });

  function draw(time: number) {
    if (!pen) return;
    const surface = y(level);
    const [r, g, b] = waterColor(level);
    pen.drawImage(back, 0, 0, width, height);
    const deep = height - surface;
    // The reflection: strips of the scene above, upside down, each pushed sideways by the waves.
    pen.save();
    pen.beginPath();
    pen.rect(0, surface, width, deep);
    pen.clip();
    const ratio = back.width / width;
    const strip = 3;
    for (let d = 0; d < deep; d += strip) {
      // In a flood the water is taller than what is above it: past the top, the sky is folded back.
      const from = Math.abs(surface - d * 1.15 - strip);
      const near = d / deep;
      const push = Math.sin(d * 0.16 + time * 1.5) * (1 + near * 9) + Math.sin(d * 0.05 - time * 0.9) * near * 12;
      pen.drawImage(back, 0, from * ratio, back.width, strip * ratio, push, surface + d, width, strip + 1);
    }
    const tint = pen.createLinearGradient(0, surface, 0, height);
    tint.addColorStop(0, `rgba(${r},${g},${b},.34)`);
    tint.addColorStop(0.55, `rgba(${r * 0.7},${g * 0.7},${b * 0.7},.8)`);
    tint.addColorStop(1, 'rgb(32,38,20)');
    pen.fillStyle = tint;
    pen.fillRect(0, surface, width, deep);
    // Light on the water, drifting with the current.
    pen.lineCap = 'round';
    for (const s of strokes) {
      const at = ((s.x + time * 0.012 * s.speed) % 1.2) - 0.1;
      const line = surface + 5 + s.y * deep * 0.72;
      pen.globalAlpha = 0.24 * (1 - s.y);
      pen.strokeStyle = '#c9cdec';
      pen.lineWidth = 0.8 + s.y * 2;
      pen.beginPath();
      pen.moveTo(at * width, line);
      pen.quadraticCurveTo((at + s.long / 2) * width, line - 2 - s.y * 3, (at + s.long) * width, line);
      pen.stroke();
    }
    pen.restore();
    pen.fillStyle = 'rgba(214,217,240,.6)';
    pen.fillRect(0, surface - 1, width, 1.5);
  }

  let last = 0;
  let visible = true;
  function frame(now: number) {
    if (visible && !still.matches) requestAnimationFrame(frame);
    if (now - last < 32) return;
    last = now;
    const share = Math.min(1, Math.max(0, now - moved) / RISE);
    level = origin + (goal - origin) * (1 - (1 - share) ** 3);
    draw(now / 1000);
  }
  const run = () => (still.matches ? draw(4) : requestAnimationFrame(frame));

  new ResizeObserver(() => {
    resize();
    draw(last / 1000 || 4);
  }).observe(stage);
  new IntersectionObserver(([entry]) => {
    const now = entry?.isIntersecting ?? true;
    if (now && !visible) {
      visible = true;
      run();
    }
    visible = now;
  }).observe(stage);
  resize();
  run();
  return {
    y: (value) => y(value),
    setLevel(value) {
      if (value === goal) return;
      goal = value;
      origin = level;
      moved = performance.now();
      if (still.matches) {
        level = value;
        draw(4);
      }
    },
  };
}
