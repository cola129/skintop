# SkinTop

A catalog of CS2 and Dota 2 skins with prices from the five most popular markets, from the most expensive to the cheapest.

- The site is in the `docs/` folder and is served via GitHub Pages.
- Prices update automatically every 6 hours (tab Actions → «Update Prices»). To run manually: Actions → «Update Prices» → Run workflow.
- Doppler phase prices from CSFloat: run `csfloat_phases.py` on your machine and replace the file `docs/csfloat_phases.json` with the new one. They are used for 14 days.
- New CS2 images: `python tools/update_images.py`, Dota: `python tools/update_dota_images.py`.

# SkinTop

Каталог скинов CS2 и Dota 2 с ценами пяти самых популярных маркетов, от самых дорогих к дешёвым.

- Сайт лежит в папке `docs/` и раздаётся через GitHub Pages.
- Цены обновляются сами каждые 6 часов (вкладка Actions → «Обновление цен»). Запустить вручную: Actions → «Обновление цен» → Run workflow.
- Цены фаз Doppler с CSFloat: запусти у себя `csfloat_phases.py` и замени файл `docs/csfloat_phases.json` на новый. Они используются 14 дней.
- Новые картинки CS2: `python tools/update_images.py`, Доты: `python tools/update_dota_images.py`.
