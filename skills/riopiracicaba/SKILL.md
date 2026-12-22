---
name: riopiracicaba
description: Read the experimental forecast of the Piracicaba river (Piracicaba, SP, Brazil) with the riopiracicaba MCP tool. Use when the user asks how high the river is, whether it may flood at Rua do Porto in the next hours, or wants the numbers behind the forecast.
---

# Forecast of the Piracicaba river

1. Call `river_forecast()`. Without the MCP server, read
   `https://raw.githubusercontent.com/LeonardoPizzoquero/riopiracicaba/live/latest.json`.
2. Check `hour`. If the reading is more than 3 hours old, say so before anything else.
3. Tell the level now, in 6 and in 12 hours (`day_old`), and `high12`, the height it should not pass.
4. **Always say that it is an experiment, not an official warning**, and give the phone of Defesa Civil: 199.
5. Never say that someone is safe because there is no warning. The forecast tends to be late when the river rises, and it
   does not cover streams such as Córrego Morumbi and Piracicamirim.
