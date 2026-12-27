# Simple Components для mGear Shifter

[English](README.md) · [Скачать ZIP](https://github.com/Buap/mgear-simple-components/archive/refs/heads/main.zip) · [Все гайды](guides/)

14 компонентов для риггинга в Autodesk Maya с [mGear Shifter](https://github.com/mgear-dev/mgear). У каждого есть редактируемый гайд, окно настроек и отдельная страница с описанием на английском.

![Контролы и суставы крыла, челюсти и колеса](docs/views/overview.svg)

## Первая сборка

1. Установите [mGear 4.3.0](https://github.com/mgear-dev/mgear/releases/tag/4.3.0) и PyMEL для вашей версии Maya. Распакуйте ZIP или клонируйте репозиторий.
2. Откройте `Documents\maya\2024\Maya.env` и укажите путь к папке **components**. Замените путь в примере на свой.

```ini
MGEAR_SHIFTER_COMPONENT_PATH = C:\rigging\mgear-simple-components\components
```

3. Если переменная уже существует, в Windows добавьте новый путь в ту же строку через точку с запятой. Перезапустите Maya. В **mGear → Shifter → Guide Manager** найдите компоненты по префиксу `simple_`.
4. В пустой сцене выберите **mGear → Shifter → Build From Guide Template File** и откройте [guides/simple_wheel_01.sgt](guides/simple_wheel_01.sgt). Появятся два колеса. Поставьте ключи на перемещение нижнего контрола вперёд и включите проигрывание, чтобы проверить вращение.

Чтобы сначала изменить расположение локаторов, выберите **Import Guide Template**. После правок выделите модель гайда и нажмите **Build from Selection**.

## Каталог

Название компонента ведёт к описанию его настроек и контролов. Схемы построены по координатам контролов и суставов одного экземпляра компонента из шаблона.

### Лицо и голова

| Компонент | Возможности | Гайд |
| --- | --- | --- |
| [`simple_eyebrows_01`](docs/simple_eyebrows_01.md) | Обе брови, зеркальная расстановка и отдельный контрол переносицы | [`.sgt`](guides/simple_eyebrows_01.sgt) |
| [`simple_eyelid_01`](docs/simple_eyelid_01.md) | Моргание, пределы открытия и слежение за взглядом. В примере два `eye_01` | [`.sgt`](guides/simple_eyelid_01.sgt) |
| [`simple_eyelid_02`](docs/simple_eyelid_02.md) | Общий контрол положения и масштаба глаза и век | [`.sgt`](guides/simple_eyelid_02.sgt) |
| [`simple_lips_01`](docs/simple_lips_01.md) | Восемь точек контура губ. В примере подключён `mouth_01` | [`.sgt`](guides/simple_lips_01.sgt) |
| [`simple_jaw_lips_01`](docs/simple_jaw_lips_01.md) | Челюсть, зубы и губы в одном гайде | [`.sgt`](guides/simple_jaw_lips_01.sgt) |
| [`simple_head_01`](docs/simple_head_01.md) | Переключение ориентации головы между шеей, корпусом и миром | [`.sgt`](guides/simple_head_01.sgt) |
| [`simple_neck_head_01`](docs/simple_neck_head_01.md) | Распределение поворота и скрутки шеи с промежуточными FK-контролами | [`.sgt`](guides/simple_neck_head_01.sgt) |

### Крылья и деформация

| Компонент | Возможности | Гайд |
| --- | --- | --- |
| [`simple_wing_01`](docs/simple_wing_01.md) | IK/FK-крылья с настройкой числа, изгиба, направления и скрутки перьев | [`.sgt`](guides/simple_wing_01.sgt) |
| [`simple_ribbon_01`](docs/simple_ribbon_01.md) | NURBS-лента с ручками Безье и сохранением объёма | [`.sgt`](guides/simple_ribbon_01.sgt) |

### Механика

| Компонент | Возможности | Гайд |
| --- | --- | --- |
| [`simple_wheel_01`](docs/simple_wheel_01.md) | Контакт с землёй, автоматическое качение, поворот и ручное вращение | [`.sgt`](guides/simple_wheel_01.sgt) |
| [`simple_knuckle_boom_01`](docs/simple_knuckle_boom_01.md) | Три секции подъёмника с одной IK-целью | [`.sgt`](guides/simple_knuckle_boom_01.sgt) |
| [`simple_robot_arm_02`](docs/simple_robot_arm_02.md) | Рука робота с одноосевыми шарнирами и штатным IK Maya | [`.sgt`](guides/simple_robot_arm_02.sgt) |
| [`simple_robot_arm_01`](docs/simple_robot_arm_01.md) | Цепочка шарниров с экспериментальным плагином `simpleHingeIk` | [`.sgt`](guides/simple_robot_arm_01.sgt) |
| [`simple_robot_leg_01`](docs/simple_robot_leg_01.md) | Шарнирная нога с фиксацией стопы через IK | [`.sgt`](guides/simple_robot_leg_01.sgt) |

## Зависимости и совместимость

Оставьте `simple_lips_01` рядом с `simple_jaw_lips_01`. Компонент челюсти использует код губ. Для примеров век и губ также нужны стандартные компоненты Shifter.

> [!WARNING]
> **Руки робота** — Для штатного IK Maya выбирайте [simple_robot_arm_02](docs/simple_robot_arm_02.md). При сборке `simple_robot_arm_01` загружается Python-плагин с внутренним ID ноды. Возможен конфликт с другими плагинами. Перед сборкой или передачей сцены прочитайте [описание солвера](docs/simple_robot_arm_01.md#the-solver-plug-in).

Все примеры проверены на Windows в Maya 2024 с PyMEL, официальным mGear 4.3.0 и локальной сборкой 4.2.7. Совместимость с другими версиями, включая mGear 5, не проверялась.

## Проверка

Запустите [тест](tests/smoke.py) через PowerShell из корня репозитория. Maya должна видеть mGear и его солверы.

```powershell
& "C:\Program Files\Autodesk\Maya2024\bin\mayapy.exe" tests/smoke.py
```

Тест собирает каждый пример в отдельной пустой сцене, проверяет источник компонента, контролы, суставы, циклические зависимости и движение переносицы. Загружается плагин руки робота. Окна настроек тест не открывает. Если mGear установлен отдельно, укажите папку с Python-пакетом `mgear` в переменной `MGEAR_SCRIPTS`.

## Лицензия

[MIT](LICENSE) © 2026 Buap. Использованы части кода mGear, в том числе челюсть из `mouth_01`. Сохранено [уведомление mGear](docs/mgear-LICENSE.txt). Ориентиром для шеи и головы служил риг Advanced Skeleton. Исходные сцены в комплект не входят.
