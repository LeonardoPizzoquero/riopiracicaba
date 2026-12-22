import '@fontsource-variable/archivo/standard.css';
import './style.css';
import { drawChart } from './chart.ts';
import {
  atHour,
  centimetres,
  checks,
  dayName,
  type Forecast,
  headline,
  levelsOf,
  logNames,
  meanError,
  metres,
  notice,
  outlook,
  parseLog,
  parseRecent,
  type Point,
  statusOf,
} from './river.ts';
import { startScene } from './scene.ts';

/** `VITE_LIVE` points to another folder, to try the page with made-up days. */
const BASE: string =
  import.meta.env.VITE_LIVE ?? 'https://raw.githubusercontent.com/LeonardoPizzoquero/riopiracicaba/live/';
const EVERY = 10 * 60_000;
const ROWS = 8;

function find<T extends HTMLElement>(id: string): T {
  const element = document.getElementById(id);
  if (!element) throw new Error(`#${id} is missing`);
  return element as T;
}

const read = async (name: string): Promise<string> => {
  const answer = await fetch(`${BASE}${name}`, { cache: 'no-cache' });
  if (!answer.ok) throw new Error(`${name}: ${answer.status}`);
  return answer.text();
};

async function readAll(now: number): Promise<{ latest: Forecast; points: Point[]; log: Forecast[] }> {
  const [latest, recent, ...logs] = await Promise.all([
    read('latest.json'),
    read('recent.json').catch(() => null),
    ...logNames(now).map((name) => read(name).catch(() => '')),
  ]);
  const log = logs.flatMap((text) => parseLog(text ?? ''));
  return {
    latest: JSON.parse(latest ?? '') as Forecast,
    points: recent ? parseRecent(JSON.parse(recent)) : levelsOf(log),
    log,
  };
}

function showChecks(log: Forecast[], points: Point[]) {
  const list = checks(log, points);
  const body = find('checks');
  if (!list.length) return;
  find('checks-empty').hidden = true;
  find('checks-table').hidden = false;
  const every = list.length > ROWS * 2 ? 3 : 1;
  body.replaceChildren(
    ...list
      .filter((_, i) => i % every === 0)
      .slice(0, ROWS)
      .map((c) => {
        const row = document.createElement('tr');
        const cells = [
          `${dayName(c.target)}, ${atHour(c.target)}`,
          metres(c.said),
          metres(c.was),
          centimetres(c.said - c.was),
        ];
        row.append(
          ...cells.map((text, i) => {
            const cell = document.createElement(i ? 'td' : 'th');
            if (!i) cell.setAttribute('scope', 'row');
            cell.textContent = text;
            return cell;
          }),
        );
        return row;
      }),
  );
  if (list.length > 1) {
    const count = `${list.length} previsões da última semana`;
    find('checks-mean').textContent = `Nas ${count}, o erro médio foi de ${centimetres(meanError(list))}.`;
  }
}

const stage = find('cena');
let scene: Awaited<ReturnType<typeof startScene>> | undefined;
let place = () => {};
stage.addEventListener('scale', () => place());

async function refresh() {
  const now = Date.now();
  const { latest, points, log } = await readAll(now);
  const status = statusOf(latest, now);
  const fresh = status !== 'stale';
  document.documentElement.dataset.status = status;
  find('nivel').textContent = headline(latest, points, status);
  find('previsao').textContent = outlook(latest, status, now);
  const alert = notice(latest, status);
  find('aviso').textContent = alert ?? 'Isto é um experimento, não um alerta oficial.';

  // The numbers first: the painting may take long on a phone.
  drawChart(find('grafico'), points, latest, fresh);
  showChecks(log, points);

  scene ??= await startScene(stage, find<HTMLCanvasElement>('agua'), latest.level).catch(() => undefined);
  scene?.setLevel(latest.level);
  const range = find('faixa');
  range.hidden = !fresh || !scene;
  find('faixa-texto').textContent = `Pode chegar a ${metres(latest.day_old.high12)} em 12 h`;
  find('marcas').hidden = !scene;
  place = () => {
    if (!scene) return;
    for (const mark of stage.querySelectorAll<HTMLElement>('[data-metros]')) {
      mark.style.top = `${scene.y(Number(mark.dataset.metros))}px`;
    }
    const top = scene.y(Math.max(latest.day_old.high12, latest.level + 0.04));
    range.style.top = `${top}px`;
    range.style.height = `${scene.y(latest.level) - top}px`;
  };
  place();
}

function failed() {
  document.documentElement.dataset.status = 'stale';
  find('nivel').textContent = 'Não consegui ler o rio agora';
  find('previsao').textContent = 'Os dados não carregaram. Confira a sua conexão e recarregue a página.';
}

void refresh().catch(failed);
setInterval(() => void refresh().catch(() => undefined), EVERY);
