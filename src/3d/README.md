# 3D-модель клуба на сайте

- `club.js`: окно просмотра (вид без крыши, снаружи, внутри, прогулка).
- `scene.js`: сцена, свет, чёрно-белая с красным обработка под картинки сайта.
- `pack.py`: упаковка модели в `site/assets/3d/club.bin` и текстуры `.webp`.

Собрать `site/assets/3d/club.js` после правок:

    npm i three@0.185.1 fflate@0.8.4 esbuild
    npx esbuild src/3d/club.js --bundle --minify --format=esm --target=es2021 --outfile=site/assets/3d/club.js

three.js и fflate распространяются по лицензии MIT, тексты лежат в `site/assets/3d/LICENSES.txt`.
