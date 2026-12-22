/** The last week and the next 12 hours, as an SVG that answers to the pointer and to the arrow keys. */
import { dayName, FLOOD, type Forecast, hourName, metres, parseTime, type Point, weekdayName } from './river.ts';

const HOUR = 3_600_000;
const NS = 'http://www.w3.org/2000/svg';

interface Shown extends Point {
  kind: 'medido' | 'previsto';
}

function node(name: string, attributes: Record<string, string | number>, text?: string): SVGElement {
  const element = document.createElementNS(NS, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, String(value));
  if (text !== undefined) element.textContent = text;
  return element;
}

export function drawChart(box: HTMLElement, points: Point[], latest: Forecast, withForecast: boolean): void {
  const now = parseTime(latest.hour);
  const past = points.filter((p) => p.time <= now);
  const said = latest.day_old;
  const next: Point[] = withForecast
    ? [
        { time: now + 6 * HOUR, level: said['6'] },
        { time: now + 12 * HOUR, level: said['12'] },
      ]
    : [];
  const high = withForecast ? said.high12 : latest.level;
  const all = [...past, ...next].map((p) => p.level);
  const top = Math.max(FLOOD, high, ...all) + 0.35;
  const bottom = Math.max(0, Math.min(...all) - 0.35);
  const start = past[0]?.time ?? now;
  const end = now + 14 * HOUR;

  function render() {
    const width = Math.max(300, box.clientWidth);
    const narrow = width < 620;
    const height = narrow ? 300 : 400;
    const pad = { left: 44, right: 12, top: 14, bottom: 34 };
    const x = (time: number) => pad.left + ((time - start) / (end - start)) * (width - pad.left - pad.right);
    const y = (level: number) => pad.top + ((top - level) / (top - bottom)) * (height - pad.top - pad.bottom);
    const svg = node('svg', { viewBox: `0 0 ${width} ${height}`, width, height, role: 'img', tabindex: 0 });
    svg.append(node('title', {}, 'Nível do rio nos últimos sete dias e a previsão para as próximas 12 horas'));

    for (let level = Math.ceil(bottom); level <= top; level++) {
      svg.append(node('line', { class: 'grid', x1: pad.left, x2: width - pad.right, y1: y(level), y2: y(level) }));
      svg.append(
        node('text', { class: 'tick', x: pad.left - 10, y: y(level) + 5, 'text-anchor': 'end' }, `${level} m`),
      );
    }
    const midnight = start - ((start - 3 * HOUR) % (24 * HOUR)) + 24 * HOUR;
    for (let day = midnight, i = 0; day < end - 6 * HOUR; day += 24 * HOUR, i++) {
      if (narrow && i % 2) continue;
      svg.append(node('text', { class: 'tick', x: x(day), y: height - 8, 'text-anchor': 'middle' }, weekdayName(day)));
      svg.append(
        node('line', { class: 'grid', x1: x(day), x2: x(day), y1: height - pad.bottom, y2: height - pad.bottom + 6 }),
      );
    }
    svg.append(node('line', { class: 'limit', x1: pad.left, x2: width - pad.right, y1: y(FLOOD), y2: y(FLOOD) }));
    // The name of the line goes to the end where the river is farther from it.
    const atStart = Math.abs((past[0]?.level ?? 0) - FLOOD) > Math.abs(high - FLOOD);
    const place = atStart
      ? { x: pad.left + 6, 'text-anchor': 'start' }
      : { x: width - pad.right - 6, 'text-anchor': 'end' };
    svg.append(node('text', { class: 'tick', ...place, y: y(FLOOD) - 9 }, `Margem: ${metres(FLOOD)}`));

    const line = (list: Point[]) => list.map((p) => `${x(p.time).toFixed(1)},${y(p.level).toFixed(1)}`).join(' ');
    if (next.length) {
      const far = x(now + 12 * HOUR);
      const corner = `${x(now)},${y(latest.level)}`;
      svg.append(
        node('polygon', {
          class: 'range',
          points: `${corner} ${far},${y(high)} ${far},${y(said['12'])} ${line(next.slice(0, 1))}`,
        }),
      );
      svg.append(node('polyline', { class: 'next', points: `${corner} ${line(next)}` }));
    }
    svg.append(node('polyline', { class: 'river', points: line(past) }));
    for (const p of next) svg.append(node('circle', { class: 'dot', cx: x(p.time), cy: y(p.level), r: 5 }));

    const shown: Shown[] = [
      ...past.map((p) => ({ ...p, kind: 'medido' as const })),
      ...next.map((p) => ({ ...p, kind: 'previsto' as const })),
    ];
    const cursor = node('g', { class: 'cursor', visibility: 'hidden' });
    const rule = node('line', { y1: pad.top, y2: height - pad.bottom });
    const spot = node('circle', { r: 6 });
    cursor.append(rule, spot);
    svg.append(cursor);
    const tip = document.createElement('output');
    tip.className = 'tip';
    let chosen = past.length - 1;
    const show = (i: number) => {
      chosen = Math.min(shown.length - 1, Math.max(0, i));
      const p = shown[chosen];
      if (!p) return;
      cursor.setAttribute('visibility', 'visible');
      rule.setAttribute('x1', String(x(p.time)));
      rule.setAttribute('x2', String(x(p.time)));
      spot.setAttribute('cx', String(x(p.time)));
      spot.setAttribute('cy', String(y(p.level)));
      tip.textContent = `${dayName(p.time)}, ${hourName(p.time)}: ${metres(p.level)} ${p.kind}`;
      tip.style.left = `${Math.min(width - 190, Math.max(pad.left, x(p.time) - 95))}px`;
      tip.hidden = false;
    };
    const hide = () => {
      cursor.setAttribute('visibility', 'hidden');
      tip.hidden = true;
    };
    hide();
    svg.addEventListener('pointermove', (event) => {
      const at = (event as PointerEvent).clientX - svg.getBoundingClientRect().left;
      let best = 0;
      shown.forEach((p, i) => {
        if (Math.abs(x(p.time) - at) < Math.abs(x(shown[best]?.time ?? 0) - at)) best = i;
      });
      show(best);
    });
    svg.addEventListener('pointerleave', hide);
    svg.addEventListener('blur', hide);
    svg.addEventListener('focus', () => show(past.length - 1));
    svg.addEventListener('keydown', (event) => {
      const step = { ArrowLeft: -1, ArrowRight: 1 }[(event as KeyboardEvent).key];
      if (step) {
        event.preventDefault();
        show(chosen + step);
      }
    });
    box.replaceChildren(svg, tip);
  }
  let known = 0;
  new ResizeObserver(() => {
    if (box.clientWidth !== known) {
      known = box.clientWidth;
      render();
    }
  }).observe(box);
}
