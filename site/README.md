# The site

[riopiracicaba.leonardopizzoquero.dev](https://riopiracicaba.leonardopizzoquero.dev), one page in Portuguese for the
people who live near the river. No framework and no server: it reads the files of the
[`live` branch](https://github.com/LeonardoPizzoquero/riopiracicaba/tree/live) in the browser, every 10 minutes.

```bash
npm ci
npm run dev
npm run format:check && npm run lint && npm run typecheck && npm test && npm run build
```

`VITE_LIVE=demo/flood/ npm run dev` reads another folder, such as `public/demo/flood/` (ignored by git), to see the page on
made-up days. On Windows with a very long path, TypeScript 7 may not find its own files: use a shorter folder.

| File           | Contents                                                                  |
| -------------- | ------------------------------------------------------------------------- |
| `src/river.ts` | what the page says: status, sentences, checks. Tested, with no page in it |
| `src/scene.ts` | the painted bank, the gauge and the water, on a canvas                    |
| `src/chart.ts` | the last week and the forecast                                            |

## Rules

- **Never say that anyone is safe**, and never forecast from a reading older than 3 hours.
- The notice and the phone of Defesa Civil stay on screen while the page scrolls.
- The scene is a measurement: water, gauge and marks share one scale, and the painting ends at 4.70 m.

## Images

- `margem.webp`, and the earth in `barranco.webp`, made from it: Almeida Júnior, _Paisagem Fluvial_, 1899, public domain,
  [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Almeida_J%C3%BAnior_-_Paisagem_Fluvial,_1899.jpg). It is a
  river landscape, not a view of the Piracicaba.
- `monte-alegre.webp`: Miguelzinho Dutra, _Monte Alegre_, 1845, Museu Republicano "Convenção de Itu", public domain,
  [Wikimedia Commons](<https://commons.wikimedia.org/wiki/File:Fazenda_Monte_Alegre,_Piracicaba,_Museu_Republicano_Conven%C3%A7%C3%A3o_de_Itu_(MR372).jpg>).
- Type: [Archivo](https://github.com/Omnibus-Type/Archivo), by Omnibus-Type, OFL.
