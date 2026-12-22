import { describe, expect, it } from 'vitest';
import {
  age,
  atHour,
  checks,
  type Forecast,
  headline,
  levelsOf,
  hourName,
  logNames,
  meanError,
  metres,
  notice,
  outlook,
  parseLog,
  parseRecent,
  parseTime,
  statusOf,
  trend,
} from './river.ts';

const said = { '6': 3.17, '12': 3.04, high12: 3.6, warning: false };
const latest: Forecast = {
  issued_at: '2026-12-22T18:12:00',
  hour: '2026-12-22T18:00:00',
  level: 3.27,
  day_old: said,
};
const at = (local: string) => parseTime(local);
const now = at('2026-12-22T18:25:00');
const week = (levels: (number | null)[]) => parseRecent({ first_hour: '2026-12-22T15:00:00', level: levels });

describe('time', () => {
  it('reads local hours as São Paulo time, wherever the reader is', () => {
    expect(at('2026-12-22T18:00:00')).toBe(Date.parse('2026-12-22T21:00:00Z'));
    expect(hourName(at('2026-12-23T00:00:00'))).toBe('0h');
    expect(atHour(at('2026-12-23T01:00:00'))).toBe('à 1h');
  });
  it('covers the last week, also across months', () => {
    expect(logNames(at('2027-01-03T10:00:00'))).toEqual(['forecasts-2026-12.jsonl', 'forecasts-2027-01.jsonl']);
    expect(logNames(at('2026-12-31T22:30:00'))).toEqual(['forecasts-2026-12.jsonl']);
  });
});

describe('what the page says', () => {
  it('on a calm day', () => {
    expect(statusOf(latest, now)).toBe('normal');
    expect(headline(latest, week([3.5, 3.4, 3.3, 3.27]), 'normal')).toBe('O rio está a 3,27\u00a0m, baixando');
    expect(outlook(latest, 'normal', now)).toBe(
      'Leitura das 18h, há 25 min. Deve ficar em 3,17\u00a0m às 0h e 3,04\u00a0m às 6h.',
    );
    expect(notice(latest, 'normal')).toBeNull();
  });
  it('before a flood and during one', () => {
    const warned = { ...latest, level: 4.1, day_old: { ...said, high12: 5.2, warning: true } };
    expect(statusOf(warned, now)).toBe('warning');
    expect(notice(warned, 'warning')).toContain('pode chegar a 5,20\u00a0m');
    expect(statusOf({ ...warned, level: 4.7 }, now)).toBe('flood');
    expect(notice(warned, 'flood')).toBe('O rio passou de 4,70\u00a0m.');
  });
  it('never forecasts from an old reading, not even in a flood', () => {
    const later = at('2026-12-22T21:01:00');
    const old = { ...latest, level: 5.5, day_old: { ...said, warning: true } };
    expect(statusOf(old, later)).toBe('stale');
    expect(headline(old, [], 'stale')).toBe('O rio estava a 5,50\u00a0m');
    expect(outlook(old, 'stale', later)).not.toContain('Deve ficar');
    expect(notice(old, 'stale')).toBeNull();
  });
  it('tells how old the reading is', () => {
    expect(age(latest, at('2026-12-22T19:10:00'))).toBe('há 1 hora');
    expect(age(latest, at('2026-12-23T03:00:00'))).toBe('há 9 horas');
    expect(age(latest, at('2026-12-26T18:00:00'))).toBe('há 4 dias');
    expect(outlook({ ...latest, hour: '2026-12-22T01:00:00' }, 'normal', at('2026-12-22T01:20:00'))).toMatch(
      /^Leitura da 1h/,
    );
  });
});

describe('the river', () => {
  it('rises, falls or stays', () => {
    expect(trend(week([3, 3, 3, 3.05]))).toBe('subindo');
    expect(trend(week([3, 3, 3, 3.04]))).toBe('estável');
    expect(trend(week([3, 3, 3, 2.9]))).toBe('baixando');
    expect(trend(week([3]))).toBe('estável');
  });
  it('skips the hours without a reading', () => {
    expect(week([3, null, 3.2]).map((p) => p.level)).toEqual([3, 3.2]);
    expect(metres(3)).toBe('3,00\u00a0m');
  });
});

describe('the forecasts that already met the river', () => {
  const log = parseLog(
    ['12', '13', '14'].map((h) => JSON.stringify({ ...latest, hour: `2026-12-22T${h}:00:00` })).join('\n') + '\n',
  );
  it('gives the levels when the file of the week is missing', () => {
    expect(levelsOf(log).map((p) => [hourName(p.time), p.level])).toEqual([
      ['12h', 3.27],
      ['13h', 3.27],
      ['14h', 3.27],
    ]);
  });
  it('compares only the hours that have come, newest first', () => {
    const list = checks(log, week([3, 3, 3, 3.27, 3.07]));
    expect(list.map((c) => c.was)).toEqual([3.07, 3.27]);
    expect(meanError(list)).toBeCloseTo(0.1);
    expect(checks(log, week([3, 3, 3]))).toEqual([]);
  });
});
