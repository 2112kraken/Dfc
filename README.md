# Dobro Fight Club, сайт

Сайт бойцовского клуба: украинская и английская версии, предзапись до открытия 24 августа 2027 года.

- `site/`: то, что лежит на хостинге
- `site/assets/contacts.js`: телефон, Instagram, Telegram и почта на сайте
- `site/api/signup.php`: приём заявок, отправка на почту и в Telegram
- `src/content.py`: все тексты, цены и расписание на двух языках
- `src/build.py`: собирает страницы из текстов
- `src/3d/`: 3D-модель клуба, как собрать, написано там же в `README.md`
- `src/release.py`: выпуск на хостинг через токен
- `docs/запуск.md`: как подключить бота, почту и хостинг

## Изменить тексты, цены или расписание

1. Правьте `src/content.py`.
2. Запустите `python3 src/build.py`. Страницы в `site/` соберутся заново.
3. Готовые `index.html` руками не правьте: следующая сборка их перезапишет.

## Видимость в поиске

Сейчас сайт закрыт от поисковиков: `noindex` стоит на каждой странице и в заголовках сервера, карты сайта нет.

Чтобы открыть перед запуском: в `src/content.py` поставьте `INDEX = True`, запустите `python3 src/build.py` и выпустите сайт. Сборка сама снимет запреты и вернёт карту сайта.

## Проверить

- `python3 tests/search.py`: сайт закрыт или открыт для поиска, как задано
- `python3 tests/form.py`: форма, с ненастоящими почтой и Telegram
- `pip install pyftpdlib pyopenssl && python3 tests/release.py`: выпуск, с ненастоящим хостингом
- `npm i jsdom && node tests/page.mjs`: страницы на двух языках

## Выпустить

**Actions**, «Выпустить сайт», **Run workflow**. Сам по себе выпуск не запускается. Доступы берутся из секретов репозитория, список в `docs/запуск.md`.

Пароли, ключи и токен бота в код не вписывайте: файл `site/api/config.php` намеренно не попадает в репозиторий.

## Лицензии

3D: three.js и fflate, MIT, тексты в `site/assets/3d/LICENSES.txt`. Шрифты Sofia Sans Extra Condensed и Onest: SIL Open Font License, тексты в `site/assets/fonts/`. Отправка почты: PHPMailer 7.4.1, LGPL 2.1, текст в `site/api/lib/`. Карта: © OpenStreetMap contributors, CC BY-SA 2.0.
