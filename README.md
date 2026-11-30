# Портфолио: спортивный центр и «Дом у берёзы»

Два учебных проекта: чертежи в DXF, предварительный расчёт конструкций, 3D-модель и визуализации.
Всё строится скриптами на Python (ezdxf, NumPy, PyMuPDF) и в Blender; проекты выполнены
с помощью ИИ-ассистента Claude.

**[Альбом портфолио (PDF, A3, 21 страница)](Portfolio_album.pdf)**

> **Учебные проекты. Не для строительства.** Расчёты предварительные и не проверялись
> инженером-конструктором.

*English summary: two student-level portfolio projects. A sports and community centre in Semey,
Kazakhstan (floor plans, sections, elevations, a 30 m steel portal frame, an RC block, foundations and
connections designed to the Eurocodes with a custom Python solver) and a one-storey house (DXF drawings,
Blender model and renders). Generated from scripts with the help of the Claude AI assistant. Not for
construction.*

## 1. Спортивно-общественный центр, г. Семей

Зал 48 × 30 м и двухэтажный блок помещений 48 × 12 м, всего около 2 590 м² помещений.

![План 1 этажа](docs/img/sport_plan.png)
![Разрезы](docs/img/sport_section.png)
![Фасады](docs/img/sport_facades.png)
![Рама и связи](docs/img/sport_frame.png)
![Карнизный и коньковый узлы](docs/img/sport_nodes.png)

| Часть | Чертежи | Записка |
|---|---|---|
| Задание на проектирование | — | [PDF](sport_center/Sportcentr_zadanie.pdf) |
| Планы, разрезы, фасады | [DXF](sport_center/Sportcentr_AR.dxf), [PDF](sport_center/Sportcentr_AR_preview.pdf) | — |
| Фундаменты, покрытие, рама (КР-1…КР-3) | [DXF](sport_center/Sportcentr_KR.dxf), [PDF](sport_center/Sportcentr_KR_preview.pdf) | [Расчёт](sport_center/Sportcentr_raschet.pdf) |
| Узлы (КР-4…КР-6) | [DXF](sport_center/Sportcentr_uzly.dxf), [PDF](sport_center/Sportcentr_uzly_preview.pdf) | [Узлы](sport_center/Sportcentr_uzly.pdf) |

Основные решения: стальные рамы пролётом 30 м с шагом 6 м (колонна UKB 762×267×147, ригель IPE 600
с карнизным и коньковым вутами), монолитный железобетонный блок, фланцевые узлы на болтах, затяжка в полу.

### Допущения и ограничения

- Снеговая и ветровая нагрузки для Семея и сопротивление грунта **приняты предположительно**.
  Изысканий нет.
- Частные коэффициенты рекомендуемые или британские, не из Национальных приложений РК.
- Свойства стальных профилей внесены по памяти и требуют сверки с сортаментом. UKB — британский профиль.
- Рама рассчитана собственным решателем (`calc.py`), проверенным на простых задачах. Для узлов
  контрольными значениями проверены только отдельные функции. В сертифицированной программе расчёт
  не проверялся.
- Не сделаны: генплан, 3D-модель центра, сейсмика, огнестойкость, жёсткость узлов, край бетона
  у анкеров, стеновые ригели, плита, лестницы, крайние колонны, армирование фундаментов.
- Рама тяжёлая (грубо около 40 кг стали на м² зала): её можно оптимизировать.

## 2. Дом у берёзы

Одноэтажный Г-образный дом, комнаты и холл 109,6 м², терраса 15,1 м². Высотные отметки, кроме
высот помещений, приняты условно.

![Вид со двора](house/renders/01_courtyard.jpg)

| Вид сверху | Кухня-гостиная |
|---|---|
| ![Вид сверху](house/renders/02_aerial.jpg) | ![Интерьер](house/renders/03_interior.jpg) |

![План в разрезе](house/renders/04_cutaway.jpg)
![План с мебелью](docs/img/house_plan.png)

Файлы: [DXF](house/Dom_u_berezy.dxf), [чертежи PDF](house/Dom_u_berezy_preview.pdf),
[модель Blender](house/Dom_u_berezy.blend).

## Сборка из исходников

Проверялось на Windows 11, Python 3.13 и Blender 5.3.

```bash
pip install -r requirements.txt
python build_all.py
```

Команда пересобирает чертежи, записки, альбом и картинки. Модель и рендеры дома собираются отдельно
(долго, нужна видеокарта или много времени): задайте переменную `BLENDER` с путём к программе и запустите
`python build_all.py --blender`.

Для чертежей нужны шрифты Arial и Times New Roman. Blender может сохранить в `.blend` путь к папке
пользователя: перед публикацией пересобранной модели это стоит проверить.

| Папка | Содержимое |
|---|---|
| `sport_center/` | `build_sport.py` (планы), `build_views.py` (разрезы, фасады), `calc.py` и `nodes.py` (расчёты), `build_struct.py` и `build_nodes.py` (конструктивные листы) |
| `house/` | `build_house.py` (чертежи), `build_3d.py` (Blender), `render.py` (PDF) |
| `docs/img/` | картинки для этой страницы |
