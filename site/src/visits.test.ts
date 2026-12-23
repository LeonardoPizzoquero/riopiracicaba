import { expect, it } from 'vitest';
import { countVisits } from './visits.ts';

it.each(['localhost', 'example.com', 'leonardopizzoquero.dev.example.com'])('counts no visits on %s', (host) => {
  expect(countVisits(host)).toBe(false);
});
