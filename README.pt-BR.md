# riopiracicaba

[English](README.md)

O nível do rio Piracicaba, na cidade de Piracicaba (SP), **6 e 12 horas à frente**. A cada hora, uma previsão é calculada
com sensores públicos e previsões de chuva, e gravada aqui antes de o rio responder.

> **Isto é um experimento, não um alerta oficial.** Ele já previu subidas tarde demais e baixas demais. Em perigo, siga a
> Defesa Civil: telefone **199**.

![O rio nos últimos 3 dias e a previsão para as próximas 12 horas](https://raw.githubusercontent.com/LeonardoPizzoquero/riopiracicaba/live/latest.svg)

Para acompanhar pelo celular, há uma [página](https://riopiracicaba.leonardopizzoquero.dev). Todas as previsões estão no [ramo `live`](https://github.com/LeonardoPizzoquero/riopiracicaba/tree/live).

## Resultados

**Ele não passou no teste final.** O modelo foi congelado com dados até setembro de 2026, e o período de outubro a
dezembro (três cheias) foi aberto uma única vez. A regra, escrita antes, pedia erros pelo menos 20% menores que os do
melhor método simples nos dois prazos.

| Erro médio com o rio acima de 3,50 m | Melhor método simples | Modelo | Diferença |
|---|---|---|---|
| 6 horas antes | 0,203 m | **0,168 m** | −17% (precisava de −20%) |
| 12 horas antes | 0,451 m | **0,344 m** | −24% |

O aviso, "o rio pode passar de 4,70 m nas próximas 12 horas", veio antes das três cheias:

| Cheia | Antecedência |
|---|---|
| 25 de outubro de 2026 | 5 horas |
| 25 de novembro de 2026 | 5 horas |
| 7 de dezembro de 2026 | 3 horas |

Foram 2 alarmes falsos, contra 4 do método simples. No uso real a antecedência é menor, porque as leituras chegam
atrasadas. O modelo que roda ao vivo foi treinado de novo até 22 de dezembro de 2026 e está sendo julgado de **janeiro a
março de 2027**: [a regra](docs/live-test.md) já está escrita.

<p>
<img src="docs/december-2026.png" width="49%" alt="A cheia de dezembro de 2026: o rio chega a 6,30 m, e a previsão de 6 horas antes acompanha com cerca de 3 horas de atraso na subida">
<img src="docs/rain-forecast.png" width="49%" alt="Chuva nas 24 horas antes de cada cheia: prevista 16, 16 e 21 mm; medida 56, 37 e 52 mm">
</p>

**Por que ele se atrasa:** a chuva. Nas 24 horas antes de cada cheia, as previsões do dia anterior deram menos da metade
do que caiu. A água leva só de 3 a 7 horas para descer de Americana, então, além disso, o rio depende de chuva que ainda
não caiu.

## Uso

```bash
pip install git+https://github.com/LeonardoPizzoquero/riopiracicaba
riopiracicaba now          # a previsão; --json mostra todos os números
riopiracicaba mcp          # serve a previsão para agentes de IA
```

No Mac, o LightGBM também precisa de `brew install libomp`. Cada previsão leva cerca de meio minuto, quase tudo esperando os serviços públicos. Para agentes, há um
[`llms.txt`](llms.txt) e uma [skill](skills/riopiracicaba/SKILL.md).

## Como funciona

1. **Leituras** de 7 sensores de nível e 7 de chuva, limpas só com o que já tinha chegado naquela hora.
2. **Previsões de chuva** de três modelos de clima (ECMWF, GFS e ICON) em 8 pontos da bacia.
3. **Dois modelos somados**: árvores de decisão (60%) e uma rede neural (40%), que lê os últimos 5 dias e percorre a chuva
   prevista. Sozinho, cada um foi pior que a soma.
4. **Um terceiro modelo** estima uma altura que o rio não deve passar 9 em cada 10 vezes. Quando ela chega a 4,70 m, sai o
   aviso. Com o rio alto ele confia demais em si: acertou 71% das vezes.

Um agente também propôs 42 versões das entradas com o [evolab](https://github.com/LeonardoPizzoquero/evolab). Nenhuma foi
melhor que a primeira, então nenhuma é usada.

As fontes e os problemas delas estão em [docs/data.md](docs/data.md) (em inglês).

## Limites

- Uma cidade, um sensor. Córregos como o Morumbi e o Piracicamirim enchem em minutos, não têm sensor público de nível e
  **não** estão cobertos.
- Sete cheias acima de 4,70 m de 2015 a setembro de 2026, e três desde então: poucas para aprender e para julgar.
- Ele não sabe nada sobre barragens, comportas ou lagoas que se rompem.

## Créditos

Leituras: Agência Nacional de Águas e Saneamento Básico (ANA) e SP Águas. Clima: [Open-Meteo](https://open-meteo.com/),
CC BY 4.0. Código: MIT.
