# riopiracicaba

[English](README.md)

O nível do rio Piracicaba, na cidade de Piracicaba (SP), **6 e 12 horas à frente**. A cada hora, uma previsão é calculada
com sensores públicos e previsões de chuva, e gravada aqui antes de o rio responder.

> **Isto é um experimento, não um alerta oficial.** Ele pode se atrasar ou prever baixo quando o rio sobe. Em perigo, siga a
> Defesa Civil: telefone **199**.

![O rio nos últimos 3 dias e a previsão para as próximas 12 horas](https://raw.githubusercontent.com/LeonardoPizzoquero/riopiracicaba/live/latest.svg)

Para acompanhar pelo celular, há uma [página](https://riopiracicaba.leonardopizzoquero.dev). Todas as previsões estão no [ramo `live`](https://github.com/LeonardoPizzoquero/riopiracicaba/tree/live).

## Resultados

**A versão 2 está ao vivo desde 22 de dezembro de 2026 e ainda não foi comprovada.** Ela é julgada de **janeiro a março
de 2027**, por [uma regra](docs/live-test.md) escrita antes.

Até lá, só há números de desenvolvimento: cada temporada de chuva de 2016 a 2026, prevista por um modelo que não a viu.
Essas temporadas ajudaram a escolher as entradas, então espere menos no uso real.

| Erro médio com o rio acima de 3,50 m | Melhor método simples | Versão 2 | Diferença |
|---|---|---|---|
| 6 horas antes | 0,238 m | **0,145 m** | −39% |
| 12 horas antes | 0,480 m | **0,303 m** | −37% |

O aviso, "o rio pode passar de 4,70 m nas próximas 12 horas", veio antes das 10 cheias do período: metade com 6 horas de
antecedência ou mais, e duas com só 2 horas. Deu 1 ou 2 alarmes falsos por ano.

**O que mudou:** oito sensores da rede do Estado, sobretudo o de Santa Bárbara d'Oeste, onde a água passa de 4 a 5 horas
antes da cidade. Se ele parar, outro conjunto de árvores assume:

| Sensores que respondem | 6 horas | 12 horas |
|---|---|---|
| Todos | −39% | −37% |
| Sem Santa Bárbara d'Oeste | −27% | −30% |
| Sem a rede do Estado | −17% | −24% |

### A versão 1 não passou no teste final

Ela foi congelada com dados até setembro de 2026, e o período de outubro a dezembro (três cheias) foi aberto uma única
vez. A regra pedia erros pelo menos 20% menores que os do melhor método simples nos dois prazos. Ela fez **−17% em 6
horas** e −24% em 12, com avisos 5, 5 e 3 horas antes das cheias e 2 alarmes falsos.

<p>
<img src="docs/december-2026.png" width="49%" alt="A cheia de dezembro de 2026: o rio chega a 6,30 m, e a previsão da versão 1, feita 6 horas antes, acompanha com cerca de 3 horas de atraso na subida">
<img src="docs/rain-forecast.png" width="49%" alt="Chuva nas 24 horas antes de cada cheia: prevista 16, 16 e 21 mm; medida 56, 37 e 52 mm">
</p>

A previsão de chuva deu menos da metade do que caiu. Mas mesmo uma previsão perfeita ajudaria pouco em 6 horas (de −18%
para −24%, por temporada): o que faltava era, sobretudo, a água que já estava a caminho.

## Uso

```bash
pip install git+https://github.com/LeonardoPizzoquero/riopiracicaba
riopiracicaba now          # a previsão; --json mostra todos os números
riopiracicaba mcp          # serve a previsão para agentes de IA
```

No Mac, o LightGBM também precisa de `brew install libomp`. A primeira previsão leva uns 2 minutos, para baixar os últimos meses; as seguintes, uns 15 segundos. Para agentes, há um
[`llms.txt`](llms.txt) e uma [skill](skills/riopiracicaba/SKILL.md).

## Como funciona

1. **Leituras** de 15 sensores de nível e 7 de chuva, limpas só com o que já tinha chegado naquela hora.
2. **Previsões de chuva** de três modelos de clima (ECMWF, GFS e ICON) em 8 pontos da bacia.
3. **Árvores de decisão** aprendem quanto o nível vai mudar. São três conjuntos, e cada hora usa o que combina com os
   sensores que responderam.
4. **Outras árvores** estimam uma altura que o rio não deve passar 9 em cada 10 vezes. Quando ela chega a 4,70 m, sai o
   aviso.

**O que não ajudou**, e não é usado: uma rede neural, oito sensores de chuva perto da cidade, previsões de chuva mais
novas, outros ajustes das árvores e 42 versões das entradas propostas por um agente com o
[evolab](https://github.com/LeonardoPizzoquero/evolab).

As fontes e os problemas delas estão em [docs/data.md](docs/data.md) (em inglês).

## Limites

- Uma cidade, um sensor. Córregos como o Morumbi e o Piracicamirim enchem em minutos, não têm sensor público de nível e
  **não** estão cobertos.
- Sete cheias acima de 4,70 m de 2015 a setembro de 2026, e três desde então: poucas para aprender e para julgar.
- Ele não sabe nada sobre barragens, comportas ou lagoas que se rompem.

## Créditos

Leituras: Agência Nacional de Águas e Saneamento Básico (ANA) e SP Águas. Clima: [Open-Meteo](https://open-meteo.com/),
CC BY 4.0. Código: MIT.
