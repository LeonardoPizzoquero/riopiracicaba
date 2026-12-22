/** Facts about the river, with no page in them: what was read, what is expected and what to say about it. */

export const FLOOD = 4.7;
const HOUR = 3_600_000;
const STALE_HOURS = 3;

export interface Said {
  '6': number;
  '12': number;
  high12: number;
  warning: boolean;
}
export interface Forecast {
  issued_at: string;
  hour: string;
  level: number;
  day_old: Said;
}
export interface Point {
  time: number;
  level: number;
}
export type Status = 'normal' | 'warning' | 'flood' | 'stale';

/** The log has local time without a zone. São Paulo has had no daylight saving time since 2019. */
export const parseTime = (local: string): number => Date.parse(`${local}-03:00`);

const format = (options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat('pt-BR', { timeZone: 'America/Sao_Paulo', ...options });
const hourOf = format({ hour: 'numeric', hourCycle: 'h23' });
const dayOf = format({ day: 'numeric', month: 'short' });
const weekdayOf = format({ weekday: 'short', day: 'numeric' });

export const metres = (value: number): string => `${value.toFixed(2).replace('.', ',')}\u00a0m`;
export const hourName = (time: number): string => `${Number.parseInt(hourOf.format(time), 10)}h`;
export const dayName = (time: number): string => dayOf.format(time).replace('.', '').replace(' de ', ' ');
export const weekdayName = (time: number): string => weekdayOf.format(time).replace('.', '').replace(',', '');
/** Feminine contraction for an hour: "à 1h", "às 6h". */
export const atHour = (time: number): string => {
  const name = hourName(time);
  return name === '1h' ? 'à 1h' : `às ${name}`;
};

export function parseRecent(file: { first_hour: string; level: (number | null)[] }): Point[] {
  const start = parseTime(file.first_hour);
  return file.level.flatMap((level, i) => (level === null ? [] : [{ time: start + i * HOUR, level }]));
}

/** Without the file of the last week, the log still has the level of each forecast. */
export const levelsOf = (log: Forecast[]): Point[] =>
  log.map((entry) => ({ time: parseTime(entry.hour), level: entry.level }));

export function statusOf(latest: Forecast, now: number): Status {
  if (now - parseTime(latest.hour) > STALE_HOURS * HOUR) return 'stale';
  if (latest.level >= FLOOD) return 'flood';
  return latest.day_old.warning ? 'warning' : 'normal';
}

/** Rising or falling: 5 cm or more in the last 3 hours. */
export function trend(points: Point[]): 'subindo' | 'baixando' | 'estável' {
  const last = points.at(-1);
  const before = last && points.findLast((p) => p.time <= last.time - 3 * HOUR);
  if (!last || !before) return 'estável';
  const change = last.level - before.level;
  if (change > 0.045) return 'subindo';
  return change < -0.045 ? 'baixando' : 'estável';
}

export function headline(latest: Forecast, points: Point[], status: Status): string {
  const level = metres(latest.level);
  if (status === 'stale') return `O rio estava a ${level}`;
  return `O rio está a ${level}, ${trend(points)}`;
}

export function age(latest: Forecast, now: number): string {
  const minutes = Math.max(0, Math.round((now - parseTime(latest.hour)) / 60_000));
  if (minutes < 60) return `há ${minutes} min`;
  const hours = Math.round(minutes / 60);
  return hours < 48 ? `há ${hours} ${hours === 1 ? 'hora' : 'horas'}` : `há ${Math.round(hours / 24)} dias`;
}

export function outlook(latest: Forecast, status: Status, now: number): string {
  const start = parseTime(latest.hour);
  const read = `Leitura das ${hourName(start)}, ${age(latest, now)}.`.replace('das 1h', 'da 1h');
  if (status === 'stale') {
    return `${read} Os sensores ou a previsão pararam de responder, então não dá para saber como ele está agora.`;
  }
  const { '6': six, '12': twelve } = latest.day_old;
  const later = [start + 6 * HOUR, start + 12 * HOUR].map(atHour);
  return `${read} Deve ficar em ${metres(six)} ${later[0]} e ${metres(twelve)} ${later[1]}.`;
}

export function notice(latest: Forecast, status: Status): string | null {
  if (status === 'flood') return `O rio passou de ${metres(FLOOD)}.`;
  if (status === 'warning') {
    return `O rio pode chegar a ${metres(latest.day_old.high12)} nas próximas 12 horas e sair da margem.`;
  }
  return null;
}

export interface Check {
  target: number;
  said: number;
  was: number;
}

/** Forecasts from 6 hours before whose hour has already come, newest first. */
export function checks(log: Forecast[], points: Point[]): Check[] {
  const level = new Map(points.map((p) => [p.time, p.level]));
  return log
    .flatMap((entry) => {
      const target = parseTime(entry.hour) + 6 * HOUR;
      const was = level.get(target);
      return was === undefined ? [] : [{ target, said: entry.day_old['6'], was }];
    })
    .sort((a, b) => b.target - a.target);
}

export const meanError = (list: Check[]): number =>
  list.reduce((sum, c) => sum + Math.abs(c.said - c.was), 0) / list.length;

export const centimetres = (value: number): string => `${Math.round(Math.abs(value) * 100)}\u00a0cm`;

/** The names of the log files that cover the last days. */
export function logNames(now: number): string[] {
  const month = (time: number) => new Date(time - 3 * HOUR).toISOString().slice(0, 7);
  return [...new Set([month(now - 7 * 24 * HOUR), month(now)])].map((m) => `forecasts-${m}.jsonl`);
}

export const parseLog = (text: string): Forecast[] =>
  text
    .split('\n')
    .filter(Boolean)
    .map((line) => JSON.parse(line) as Forecast);
