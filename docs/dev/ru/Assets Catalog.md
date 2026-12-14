# Каталог ассетов

При поиске ресурсов следует учитывать также Patch Assets и деревья `_localized/<language>/` и `_jurisdiction/<jurisdiction>/`, которые могут содержать альтернативные и уникальные ресурсы.

Организация источников и устройство VFS описаны в [Game Assets](Game%20Assets.md).

Назначение и взаимосвязи форматов описаны в [Game Formats](Game%20Formats.md).

## Содержание

- [Runtime](#runtime)
- [Оружие](#оружие)
- [Броня и экипировка](#броня-и-экипировка)
- [Персонажи и NPC](#персонажи-и-npc)
- [Мутанты](#мутанты)
- [Артефакты и аномалии](#артефакты-и-аномалии)
- [Предметы](#предметы)
- [Окружение и объекты мира](#окружение-и-объекты-мира)
- [Блоки и материалы](#блоки-и-материалы)
- [Убежище](#убежище)
- [Группировки и кланы](#группировки-и-кланы)
- [Карты и локации](#карты-и-локации)
- [Интерфейс](#интерфейс)
- [Звуки, музыка и озвучка](#звуки-музыка-и-озвучка)
- [Эффекты](#эффекты)
- [Текстовые ресурсы](#текстовые-ресурсы)
- [Справочник и кодекс](#справочник-и-кодекс)

## Runtime

| Ресурсы                             | Путь в `stalcraft/`                  |
| :---------------------------------- | :----------------------------------- |
| Конфиги и данные персонажей         | `config/`                            |
| Map Cache                           | `map_cache/<version>/`               |
| Map Cache (Rust клиент)             | `session-cache/map_cache/<version>/` |
| Записи игровых сессий (Rust клиент) | `session-recordings/`                |

## Оружие

| Ресурсы                         | Путь в `modassets/assets/`                                                       |
| :------------------------------ | :------------------------------------------------------------------------------- |
| Модели огнестрельного оружия    | `weapons/models/weapons/`                                                        |
| Модели холодного оружия         | `weapons/models/meleeweapons/`                                                   |
| Модели обвесов                  | `weapons/models/attachments/`                                                    |
| Модели брелков                  | `weapons/models/attachments/accessories/acc/`                                    |
| Модели гильз                    | `weapons/models/sleeves/`                                                        |
| Модели гранат                   | `weapons/models/weapons/grenades/`                                               |
| Модели болтов                   | `weapons/models/weapons/bolt/`                                                   |
| Анимации оружия от первого лица | `highpoly/animations/`                                                           |
| Иконки огнестрельного оружия    | `weapons/textures/items/weapons/`                                                |
| Иконки холодного оружия         | `weapons/textures/items/melee/`                                                  |
| Иконки обвесов                  | `weapons/textures/items/att/`                                                    |
| Иконки брелков                  | `weapons/textures/items/att/accessories/`                                        |
| Иконки боеприпасов              | `weapons/textures/items/ammo/`                                                   |
| Иконки гранат                   | `weapons/textures/items/grenades/`                                               |
| Иконки болтов                   | `weapons/textures/items/bolts/`                                                  |
| Иконки красок оружия            | `weapons/textures/items/paints/`                                                 |
| Иконки обликов оружия           | `weapons/textures/items/weapons/styles/`, `weapons/textures/items/melee/styles/` |
| Иконки мотивов оружия           | `weapons/textures/items/weapons/motives/`                                        |
| Звуки оружия                    | `weapons/sound/`                                                                 |

> [!note]
> Модели оружия обычно находятся в подкаталогах, названных по техническому обозначению оружия.
> Внутри могут находиться модели LOD, дополнительные текстуры, а также подкаталоги `skins/`, `style_*` и `motif_*`.
> Анимации от первого лица часто именуются по шаблону `wpn_fp_<name>.mcvd`.
> Названия моделей, анимаций, звуков и иконок не обязательно совпадают.

### Обвесы

| Ресурсы                  | Путь в `modassets/assets/`                                                                                                                                 |
| :----------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Дульные устройства       | `weapons/models/attachments/barels/`                                                                                                                       |
| Прицелы                  | `weapons/models/attachments/skope/`                                                                                                                        |
| Рукоятки                 | `weapons/models/attachments/handgrips/`, `weapons/models/attachments/handle/`                                                                              |
| Магазины                 | `weapons/models/attachments/natomag/`, `weapons/models/attachments/rumag/`, `weapons/models/attachments/pistolmag/`, `weapons/models/attachments/newymag/` |
| Приклады                 | `weapons/models/attachments/butt/`, `weapons/models/attachments/sklad_priklad/`                                                                            |
| Планки крепления         | `weapons/models/attachments/planks/`                                                                                                                       |
| Подствольные гранатомёты | `weapons/models/attachments/launcher/`                                                                                                                     |
| Лазерные целеуказатели   | `weapons/models/attachments/lcu/`                                                                                                                          |
| Фонари                   | `weapons/models/attachments/flashlights/`                                                                                                                  |

> [!note]
> Обвесы также могут находиться в подкаталогах конкретного оружия внутри `weapons/models/attachments/`.

## Броня и экипировка

| Ресурсы                           | Путь в `modassets/assets/`                                                           |
| :-------------------------------- | :----------------------------------------------------------------------------------- |
| Модели брони                      | `stalker/models/armor/`                                                              |
| Модели рюкзаков и контейнеров     | `stalker/models/backpacks/`                                                          |
| Модели бронепластин               | `stalker/models/items/armorplate/`                                                   |
| Текстуры красок брони             | `stalker/textures/armor/`                                                            |
| Иконки брони                      | `stalker/textures/items/armor/`                                                      |
| Иконки рюкзаков и контейнеров     | `stalker/textures/items/backpacks/`                                                  |
| Иконки бронепластин               | `stalker/textures/items/armorplates/`                                                |
| Иконки обликов брони и экипировки | `stalker/textures/items/armor/styles/`, `stalker/textures/items/backpacks/styles/`   |
| Иконки мотивов                    | `stalker/textures/items/armor/motives/`, `stalker/textures/items/backpacks/motives/` |

> [!note]
> В каталоге отдельного комплекта брони могут находиться основная модель, модель рук (`*_hands.mcsb`), варианты модели без шлема и дополнительные текстуры.
> Ресурсы обликов и мотивов встречаются в подкаталогах `style_*` и `motif_*` внутри каталогов соответствующих моделей.

## Персонажи и NPC

| Ресурсы                      | Путь в `modassets/assets/`                                                   |
| :--------------------------- | :--------------------------------------------------------------------------- |
| Модели персонажей            | `stalkerplayer/`, `highpoly/character.mcsb`, `highpoly/character_hands.mcsb` |
| Головы игроков               | `stalkerplayer/heads/players/`                                               |
| Головы уникальных персонажей | `stalkerplayer/heads/unique/`                                                |
| Головы универсальные         | `stalkerplayer/heads/universal/`                                             |
| Головы блаженных и зомби     | `stalkerplayer/heads/blessed/`, `stalkerplayer/heads/zombie/`                |
| Коллайдеры персонажей        | `gloomycore/colliders/`                                                      |
| Текстуры тел                 | `stalkerplayer/bodies/`                                                      |
| Ресурсы ARKit                | `stalkerplayer/arkit/`                                                       |
| Текстуры NPC                 | `customnpcs/textures/entity/`                                                |

### Анимации

| Ресурсы                                     | Путь в `modassets/assets/`                                                                                                                            |
| :------------------------------------------ | :---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Модели персонажей для анимаций              | `highpoly/character/origin.mcsb`, `highpoly/character/originpov.mcsb`, `highpoly/character/originShnir.mcsb`, `highpoly/character/origintechnar.mcsb` |
| Библиотеки анимаций персонажей              | `highpoly/character/animations/`                                                                                                                      |
| Библиотеки анимаций от первого лица         | `highpoly/character/animationspov/`                                                                                                                   |
| Анимации оружия и предметов от первого лица | `highpoly/animations/`                                                                                                                                |
| Анимации NPC                                | `highpoly/character/animationsnpc/`, `customnpcs/anim/`                                                                                               |
| Анимации зомби                              | `highpoly/character/animationszombie/`                                                                                                                |
| Анимации Шныря и Технаря                    | `highpoly/character/animationsShnir/`, `highpoly/character/animationstechnar/`                                                                        |
| Касты анимаций                              | `highpoly/character/casts/`, `highpoly/firstperson/`                                                                                                  |
| Лицевая анимация                            | `highpoly/lipsync/`                                                                                                                                   |
| Анимации головы                             | `stalkerplayer/head_animations/`                                                                                                                      |
| Анимации главного меню                      | `stalker/anims/menu/`                                                                                                                                 |

> [!note]
> Лицевая анимация хранится отдельно от моделей голов.
> Библиотеки `pack.mcal` в `highpoly/character/animations/` и `highpoly/character/animationspov/` также встречаются в Patch Assets.

## Мутанты

| Ресурсы                         | Путь в `modassets/assets/`               |
| :------------------------------ | :--------------------------------------- |
| Модели и анимации мутантов      | `stalkermobs/models/`                    |
| Модели Ragdoll                  | `ragdolls/models/`                       |
| Модели логовищ за спот          | `customitems/models/blocks/mutant_nest/` |
| Коллайдеры мутантов             | `gloomycore/colliders/`                  |
| Иконки лута с мутантов          | `customitems/textures/items/mobs/`       |
| Эффекты мутантов                | `stalkermobs/textures/particles/`        |
| Звуки мутантов                  | `stalkermobs/sound/`                     |
| Конфигурации поведения мутантов | `stalkermobs/configs/`                   |

> [!note]
> Модели организованы преимущественно по видам существ, например `boar/`, `krovosos/` и `snork/`.
> Каталоги Ragdoll используют аналогичные обозначения видов и содержат также модели других сущностей.

## Артефакты и аномалии

| Ресурсы                        | Путь в `modassets/assets/`           |
| :----------------------------- | :----------------------------------- |
| Модели артефактов              | `stalker/models/artefacts/`          |
| Модели аномалий                | `anomalies/models/`                  |
| Коллайдеры аномалий            | `anomalies/trace/`                   |
| Текстуры аномалий и детекторов | `anomalies/textures/`                |
| Иконки артефактов              | `stalker/textures/items/artefacts/`  |
| Изображения для справочника    | `gloomycore/handbook/img/anomalies/` |
| Эффекты артефактов             | `effects/particles/artefacts/`       |
| Эффекты аномалий               | `effects/particles/anomalies/`       |
| Звуки артефактов               | `stalker/sound/artefact/`            |
| Звуки аномалий                 | `anomalies/sound/`                   |

> [!note]
> Модели артефактов сгруппированы в том числе по семействам `electra/`, `jarka/`, `karusel/`, `kisel/`, `puh/`, `puzir/` и `voronka/`.

## Предметы

| Ресурсы                              | Путь в `modassets/assets/`                                                     |
| :----------------------------------- | :----------------------------------------------------------------------------- |
| Модели предметов                     | `customitems/models/items/`, `customitems/models/items/misc/`                  |
| Модели бартерных предметов           | `customitems/models/items/barter/`                                             |
| Модели квестовых предметов           | `customitems/models/items/quest/`                                              |
| Модели медикаментов                  | `stalker/models/items/meds/`                                                   |
| Модели еды и напитков                | `stalker/models/food/`, `stalker/models/items/food/`                           |
| Модели детекторов                    | `weapons/models/weapons/detektor_model/`                                       |
| Модели детекторов широкого диапазона | `customitems/models/items/misc/wide_range_detectors/`                          |
| Модели приборов ночного видения      | `customitems/models/items/nvd/`                                                |
| Модели PDA                           | `customitems/models/items/pda/`                                                |
| Модели приёмника                     | `customitems/models/items/priemnik/`                                           |
| Модели модулей                       | `customitems/models/items/modules/`                                            |
| Модели наручников                    | `handcuffs/models/`                                                            |
| Модели ключей                        | `customitems/models/items/misc/keys/`                                          |
| Модели ключниц                       | `customitems/models/items/misc/keyholders/`                                    |
| Модели контейнеров и ящиков          | `customitems/models/items/containers/`                                         |
| Модели кейсов                        | `shop/models/`, `customitems/models/items/cases/`                              |
| Модели валют                         | `currency/models/`                                                             |
| Модели виниловых пластинок           | `customitems/models/items/misc/vinyl/`                                         |
| Иконки предметов                     | `customitems/textures/items/`, `stalker/textures/items/`                       |
| Иконки бартерных предметов           | `customitems/textures/items/barter/`, `customitems/textures/items/barter_old/` |
| Иконки квестовых предметов           | `customitems/textures/items/quest/`                                            |
| Иконки кейсов                        | `customitems/textures/items/lootboxes/`                                        |
| Иконки валют                         | `currency/textures/items/`                                                     |
| Иконки частей снаряжения             | `customitems/textures/items/parts/`                                            |
| Иконки частей схем                   | `customitems/textures/items/schemes/`                                          |
| Иконки бартерных купонов и талонов   | `customitems/textures/items/barter_coupons/`                                   |
| Иконки наборов предметов             | `customitems/textures/items/packs/`                                            |
| Иконки предметов крафта              | `stalker/textures/items/craft/`                                                |
| Иконки схронов                       | `stalker/textures/items/stashes/`                                              |
| Иконки виниловых пластинок           | `customitems/textures/items/vinyl/`                                            |
| Звуки медикаментов                   | `stalker/sound/medicaments/`                                                   |
| Звуки еды и напитков                 | `stalker/sound/food/`                                                          |

## Окружение и объекты мира

| Ресурсы                 | Путь в `modassets/assets/`                                                                                           |
| :---------------------- | :------------------------------------------------------------------------------------------------------------------- |
| Модели объектов мира    | `customitems/models/blocks/`                                                                                         |
| Модели игровых объектов | `gameobjects/models/`                                                                                                |
| Объекты окружения       | `customitems/models/blocks/la/`, `customitems/models/blocks/decors/`                                                 |
| Мебель                  | `customitems/models/blocks/furniture/`, `customitems/models/blocks/mebel/`                                           |
| Транспорт               | `customitems/models/blocks/vehicles/`, `customitems/models/blocks/decors/vehicle/`                                   |
| Железнодорожные объекты | `customitems/models/blocks/jd/`                                                                                      |
| Растительность          | `customitems/models/blocks/trees/`, `customitems/models/blocks/grass/`, `vegetation/models/`, `vegetation/textures/` |
| Осветительные приборы   | `customitems/models/blocks/lamp/`                                                                                    |
| Электрооборудование     | `customitems/models/blocks/elprib/`                                                                                  |
| Ограды                  | `customitems/models/blocks/zabor/`, `customitems/models/blocks/decors/fence/`                                        |
| Двери и окна            | `customitems/models/blocks/decors/doors/`, `customitems/models/blocks/decors/windows/`                               |
| Лестницы                | `customitems/models/blocks/stairs/`                                                                                  |
| Трубы                   | `customitems/models/blocks/tubes/`                                                                                   |
| Дороги                  | `customitems/models/blocks/decors/roads/`                                                                            |
| Знаки и указатели       | `customitems/models/blocks/signs/`                                                                                   |
| Костры                  | `customitems/models/blocks/campfire/`                                                                                |
| Схроны                  | `customitems/models/blocks/stashes/`                                                                                 |
| Обыскиваемые объекты    | `customitems/models/blocks/objects_looting/`                                                                         |
| Сейфы                   | `customitems/models/blocks/safe/`                                                                                    |
| Квестовые объекты       | `customitems/models/blocks/quest_obj/`, `customitems/models/blocks/quest_botwin/`                                    |
| Объекты подземелий      | `customitems/models/blocks/dungeon/`                                                                                 |
| Объекты операций        | `customitems/models/blocks/operations/`, `customitems/models/blocks/operations_w/`                                   |
| Объекты событий         | `customitems/models/blocks/ivent/`, `customitems/models/blocks/ivents/`                                              |
| Коллайдеры              | `customitems/models/trace/`, `gameobjects/trace/`                                                                    |
| Декали                  | `customitems/models/blocks/decals/`                                                                                  |

> [!note]
> Объекты одной категории могут встречаться как в специализированных подкаталогах `blocks/`, так и в `la/` и `decors/`.
> Модели объектов могут иметь несколько уровней детализации (LOD), обозначенных суффиксами `_lod1`, `_lod2` и т. д.

### Каталог `la/`

| Ресурсы                               | Путь в `modassets/assets/`                                                                                                                                                          |
| :------------------------------------ | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Строительные и архитектурные элементы | `customitems/models/blocks/la/buildings_decor/`, `customitems/models/blocks/la/beton/`, `customitems/models/blocks/la/basement_decor/`                                              |
| Ограды                                | `customitems/models/blocks/la/chainlink/`, `customitems/models/blocks/la/barbed_wire/`, `customitems/models/blocks/la/slate_fence/`                                                 |
| Мебель                                | `customitems/models/blocks/la/chair/`, `customitems/models/blocks/la/sofa_armchair/`, `customitems/models/blocks/la/stul_and_stol/`, `customitems/models/blocks/la/wooden_shelves/` |
| Бытовая техника                       | `customitems/models/blocks/la/refrigerator/`, `customitems/models/blocks/la/television/`, `customitems/models/blocks/la/vacuum_cleaner/`                                            |
| Книги и книжные полки                 | `customitems/models/blocks/la/books/`, `customitems/models/blocks/la/book_stacks/`, `customitems/models/blocks/la/bookcase/`                                                        |
| Железнодорожные вагоны                | `customitems/models/blocks/la/vagon_pass/`                                                                                                                                          |
| Техника и транспорт                   | `customitems/models/blocks/la/sawn_vehicles/`, `customitems/models/blocks/la/t34_85/`, `customitems/models/blocks/la/tiger_e/`                                                      |
| Уличное освещение                     | `customitems/models/blocks/la/street_flashlight/`                                                                                                                                   |
| Мусор                                 | `customitems/models/blocks/la/trash/`                                                                                                                                               |

## Блоки и материалы

| Ресурсы                              | Путь в `modassets/assets/`                                           |
| :----------------------------------- | :------------------------------------------------------------------- |
| Массив текстур блоков                | `stalcraft/textures/blockMap.texarr`                                 |
| Зашифрованные массивы текстур блоков | `stalcraft/textures/blockMap.ta`, `stalcraft/textures/hrblockMap.ta` |
| Текстуры инструментов ProBuilder     | `probuilder/textures/items/`                                         |
| Конфигурации CTM                     | `stalcraft/ctmpatcher/`                                              |
| Ресурсы неба                         | `gloomycore/sky/`                                                    |
| Текстуры неба (HDRI)                 | `gloomycore/sky/hdri/`                                               |

## Убежище

| Ресурсы                    | Путь в `modassets/assets/`                                              |
| :------------------------- | :---------------------------------------------------------------------- |
| Модели объектов убежища    | `customitems/models/blocks/hideout/`                                    |
| Генераторы                 | `customitems/models/blocks/hideout/generator/`                          |
| Кухонное оборудование      | `customitems/models/blocks/hideout/kitchen/`                            |
| Лабораторное оборудование  | `customitems/models/blocks/hideout/laboratory/`                         |
| Оборудование мастерской    | `customitems/models/blocks/hideout/workshop/`                           |
| Хранилища                  | `customitems/models/blocks/hideout/storage/`                            |
| Стенды для оружия          | `customitems/models/blocks/hideout/weapon_display/`                     |
| Коллекционные объекты      | `customitems/models/blocks/hideout_collectible/`                        |
| Иконки предметов убежища   | `customitems/textures/items/hideout/`                                   |
| Интерфейс убежища и крафта | `stalker/textures/gui/hideout/`, `stalker/textures/gui/hideout_crafts/` |
| Звуки убежища              | `stalker/sound/hideout/`                                                |

## Группировки и кланы

| Ресурсы                           | Путь в `modassets/assets/`                                       |
| :-------------------------------- | :--------------------------------------------------------------- |
| Модели объектов подразделений     | `stalkerclans/models/`, `customitems/models/blocks/clanbazi/`    |
| Текстуры эмблем подразделений     | `stalkerclans/textures/logo/`, `stalkerclans/textures/logo-dds/` |
| Иконки предметов подразделений    | `stalkerclans/textures/items/`                                   |
| Иконки сессионных боёв            | `stalkerclans/battlefields/icons/`                               |
| Интерфейс подразделений и фракций | `stalkerclans/textures/gui/`, `stalker/textures/gui/alliances/`  |
| Звуки подразделений               | `stalkerclans/sound/`, `stalkerclans/stream/`                    |

## Карты и локации

| Ресурсы                     | Путь в `modassets/assets/`                             |
| :-------------------------- | :----------------------------------------------------- |
| Тайлы карт                  | `pda/map/`                                             |
| Глобальная карта            | `pda/global_map/`                                      |
| Тайлы других карт           | `pda/map*/`                                            |
| Оверлеи карт                | `pda/map_overlay/`, `pda/map-sovhoz_overlay/`          |
| Иконки карт и маркеры       | `stalker/textures/map/`, `stalker/textures/waypoints/` |
| Загрузочные экраны локаций  | `stalker/textures/loadscreen/`                         |
| Изображения для справочника | `gloomycore/handbook/img/locations/`                   |
| Сцены безопасных зон        | `stalker/slices/`                                      |

> [!note]
> Тайлы одной карты могут быть распределены между несколькими источниками ассетов.
> Подробнее об организации ресурсов карт см. в [Game Assets](Game%20Assets.md).

## Интерфейс

| Ресурсы              | Путь в `modassets/assets/`                                                       |
| :------------------- | :------------------------------------------------------------------------------- |
| Текстуры интерфейса  | `stalker/textures/gui/`, `gloomycore/textures/gui/`                              |
| Главное меню         | `stalker/textures/gui/mainmenu/`                                                 |
| HUD                  | `stalker/textures/gui/hud/`, `weapons/textures/gui/`                             |
| Инвентарь            | `stalker/textures/gui/inventory/`                                                |
| Магазин              | `stalker/textures/gui/shop/`, `shop/textures/gui/`                               |
| Бартер               | `stalker/textures/gui/barter/`                                                   |
| Аукцион              | `auction/textures/gui/`                                                          |
| Обмен                | `trade/textures/gui/`                                                            |
| Чат                  | `chat/textures/gui/`                                                             |
| PDA                  | `pda/textures/gui/`                                                              |
| Оформление профиля   | `stalker/textures/gui/customisation/`, `stalcraft/textures/items/customisation/` |
| Боевой пропуск       | `stalker/textures/gui/sbattlepass/`                                              |
| Контракты            | `stalker/textures/gui/contract/`                                                 |
| Операции             | `stalker/textures/gui/operations/`                                               |
| DMZ                  | `stalker/textures/gui/dmz/`, `stalker/textures/gui/dmz_scoreboard/`              |
| Ремонт и модификация | `stalker/textures/gui/repairman/`                                                |
| Модули               | `stalker/textures/gui/modules/`                                                  |
| Ресурсы Figma        | `stalker/figma/`, `stalker/figma_gui/`                                           |
| Шрифты               | `gloomycore/fonts/`, `auction/fonts/`                                            |

## Звуки, музыка и озвучка

| Ресурсы                        | Путь в `modassets/assets/`                                       |
| :----------------------------- | :--------------------------------------------------------------- |
| Звуки игровых систем и событий | `stalker/sound/`, `stalker/stream/`, `stalker/streamrandom/`     |
| Реплики NPC                    | `customnpcs/music/steven/sounds/`                                |
| Квестовая озвучка              | `customnpcs/music/quest/`                                        |
| Аудиозаписи и озвучка          | `stalkersounds/music/`                                           |
| Реплики диктора                | `stalkersounds/stream/annotator/`                                |
| Радио                          | `stalkersounds/stream/radio/`                                    |
| Гитарные записи                | `stalkersounds/stream/guitar_na/`                                |
| Музыка боёв с боссами          | `stalker/music/bossfight/`, `stalker/stream/bossfight/`          |
| Звуковое окружение локаций     | `stalker/stream/ambience/`, `stalker/sound/closeenvironment/`    |
| Звуки объектов окружения       | `stalker/sound/decor/`                                           |
| Звуки контейнеров              | `stalker/sound/containers/`                                      |
| Звуки шагов                    | `stalcraft/sound/step/`, `stalcraft/sound/stepmobs/`             |
| Звуки выброса                  | `ejection/sound/`, `ejection/stream/`, `stalker/sound/ejection/` |
| Звуки интерфейса и уведомлений | `gloomycore/sound/`, `stalker/sound/notification/`               |
| Звуковые банки FMOD (AES)      | `gloomycore/banks/`                                              |

> [!note]
> Озвучка и оригинальный саундтрек (OST) хранятся в зашифрованных банках FMOD в `gloomycore/banks/`.
> Отдельные звуковые ресурсы доступны вне банков, в том числе в `_localized/<language>/`.

## Эффекты

| Ресурсы              | Путь в `modassets/assets/`                                                                                                                             |
| :------------------- | :----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Ресурсы эффектов     | `effects/particles/`                                                                                                                                   |
| Модели эффектов      | `effects/models/`                                                                                                                                      |
| Текстуры эффектов    | `effects/textures/`, `stalker/textures/particles/`, `stalker/textures/new_effects_texture/`                                                            |
| Эффекты оружия       | `effects/particles/weapons/`, `effects/particles/bullet_hit/`, `effects/particles/grenades/`, `weapons/textures/particles/`, `weapons/textures/flash/` |
| Эффекты ближнего боя | `effects/particles/melee/`                                                                                                                             |
| Эффекты погоды       | `effects/particles/weather/`                                                                                                                           |
| Эффекты воды         | `effects/particles/water/`                                                                                                                             |
| Эффекты освещения    | `effects/particles/light/`                                                                                                                             |
| Эффекты окружения    | `effects/particles/decoration_particles/`                                                                                                              |

## Текстовые ресурсы

| Ресурсы                                  | Путь в `modassets/assets/`                   |
| :--------------------------------------- | :------------------------------------------- |
| Файлы локализации игры                   | `stalker/lang/`                              |
| Файлы локализации интерфейса             | `gloomycore/lang/`                           |
| Субтитры NPC                             | `customnpcs/subtitles/`, `customnpcs/music/` |
| Субтитры аудиодневников и других записей | `stalker/subtitles/`                         |
| Субтитры видеоматериалов                 | `stalkerguide/video/`                        |

> [!note]
> Файлы `.lang` позволяют найти ключ локализации по игровому названию и использовать его для поиска связанных ресурсов.
> Альтернативные файлы локализации могут находиться в `_jurisdiction/<jurisdiction>/`.

## Справочник и кодекс

| Ресурсы                     | Путь в `modassets/assets/`                    |
| :-------------------------- | :-------------------------------------------- |
| Статьи игрового справочника | `stalkerguide/handbook/articles/`             |
| Материалы кодекса           | `stalkerguide/handbook/codex/`                |
| Изображения справочника     | `gloomycore/handbook/img/`                    |
| Звуки справочника           | `stalkerguide/sound/`, `stalkerguide/stream/` |
| Видеоматериалы              | `stalkerguide/video/`                         |

> [!note]
> Статьи справочника и записи кодекса представлены файлами `.md`, рядом с которыми могут находиться изображения и звуковые ресурсы.
