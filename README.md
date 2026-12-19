# SkinTop

Каталог скинов CS2 и Dota 2 с ценами пяти маркетов, от самых дорогих к дешёвым.

- Сайт лежит в папке `docs/` и раздаётся через GitHub Pages.
- Цены обновляются сами каждые 6 часов (вкладка Actions → «Обновление цен»). Запустить вручную: Actions → «Обновление цен» → Run workflow.
- Цены фаз Doppler с CSFloat: запусти у себя `csfloat_phases.py` и замени файл `docs/csfloat_phases.json` на новый. Они используются 14 дней.
- Новые картинки CS2: `python tools/update_images.py`, Доты: `python tools/update_dota_images.py`.
