# Assets Catalog

When looking for resources, also check Patch Assets and the `_localized/<language>/` and `_jurisdiction/<jurisdiction>/` trees, which may contain alternative and unique resources.

Resource source organization and VFS structure are described in [Game Assets](Game%20Assets.md).

The purpose and relationships of formats are described in [Game Formats](Game%20Formats.md).

## Contents

- [Runtime](#runtime)
- [Weapons](#weapons)
- [Armor and Equipment](#armor-and-equipment)
- [Characters and NPCs](#characters-and-npcs)
- [Mutants](#mutants)
- [Artifacts and Anomalies](#artifacts-and-anomalies)
- [Items](#items)
- [Environment and World Objects](#environment-and-world-objects)
- [Blocks and Materials](#blocks-and-materials)
- [Hideout](#hideout)
- [Factions and Clans](#factions-and-clans)
- [Maps and Locations](#maps-and-locations)
- [User Interface](#user-interface)
- [Sound, Music and Voice-over](#sound-music-and-voice-over)
- [Effects](#effects)
- [Text Resources](#text-resources)
- [Handbook and Codex](#handbook-and-codex)

## Runtime

| Resources                             | Path in `stalcraft/`                 |
| :------------------------------------ | :----------------------------------- |
| Character configs and data            | `config/`                            |
| Map Cache                             | `map_cache/<version>/`               |
| Map Cache (Rust client)               | `session-cache/map_cache/<version>/` |
| Game session recordings (Rust client) | `session-recordings/`                |

## Weapons

| Resources                      | Path in `modassets/assets/`                                                      |
| :----------------------------- | :------------------------------------------------------------------------------- |
| Firearm models                 | `weapons/models/weapons/`                                                        |
| Melee weapon models            | `weapons/models/meleeweapons/`                                                   |
| Attachment models              | `weapons/models/attachments/`                                                    |
| Charm models                   | `weapons/models/attachments/accessories/acc/`                                    |
| Cartridge case models          | `weapons/models/sleeves/`                                                        |
| Grenade models                 | `weapons/models/weapons/grenades/`                                               |
| Bolt models                    | `weapons/models/weapons/bolt/`                                                   |
| First-person weapon animations | `highpoly/animations/`                                                           |
| Firearm icons                  | `weapons/textures/items/weapons/`                                                |
| Melee weapon icons             | `weapons/textures/items/melee/`                                                  |
| Attachment icons               | `weapons/textures/items/att/`                                                    |
| Charm icons                    | `weapons/textures/items/att/accessories/`                                        |
| Ammunition icons               | `weapons/textures/items/ammo/`                                                   |
| Grenade icons                  | `weapons/textures/items/grenades/`                                               |
| Bolt icons                     | `weapons/textures/items/bolts/`                                                  |
| Weapon paint icons             | `weapons/textures/items/paints/`                                                 |
| Weapon style icons             | `weapons/textures/items/weapons/styles/`, `weapons/textures/items/melee/styles/` |
| Weapon motif icons             | `weapons/textures/items/weapons/motives/`                                        |
| Weapon sounds                  | `weapons/sound/`                                                                 |

> [!note]
> Weapon models are usually located in subdirectories named after weapon technical identifiers.
> These may contain LOD models, additional textures and `skins/`, `style_*` and `motif_*` subdirectories.
> First-person animations often follow the naming pattern `wpn_fp_<name>.mcvd`.
> Model, animation, sound and icon names do not necessarily match.

### Attachments

| Resources                     | Path in `modassets/assets/`                                                                                                                                |
| :---------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Muzzle devices                | `weapons/models/attachments/barels/`                                                                                                                       |
| Sights                        | `weapons/models/attachments/skope/`                                                                                                                        |
| Grips                         | `weapons/models/attachments/handgrips/`, `weapons/models/attachments/handle/`                                                                              |
| Magazines                     | `weapons/models/attachments/natomag/`, `weapons/models/attachments/rumag/`, `weapons/models/attachments/pistolmag/`, `weapons/models/attachments/newymag/` |
| Stocks                        | `weapons/models/attachments/butt/`, `weapons/models/attachments/sklad_priklad/`                                                                            |
| Mounting rails                | `weapons/models/attachments/planks/`                                                                                                                       |
| Underbarrel grenade launchers | `weapons/models/attachments/launcher/`                                                                                                                     |
| Laser sights                  | `weapons/models/attachments/lcu/`                                                                                                                          |
| Flashlights                   | `weapons/models/attachments/flashlights/`                                                                                                                  |

> [!note]
> Attachments may also be located in subdirectories for specific weapons within `weapons/models/attachments/`.

## Armor and Equipment

| Resources                       | Path in `modassets/assets/`                                                          |
| :------------------------------ | :----------------------------------------------------------------------------------- |
| Armor models                    | `stalker/models/armor/`                                                              |
| Backpack and container models   | `stalker/models/backpacks/`                                                          |
| Armor plate models              | `stalker/models/items/armorplate/`                                                   |
| Armor paint textures            | `stalker/textures/armor/`                                                            |
| Armor icons                     | `stalker/textures/items/armor/`                                                      |
| Backpack and container icons    | `stalker/textures/items/backpacks/`                                                  |
| Armor plate icons               | `stalker/textures/items/armorplates/`                                                |
| Armor and equipment style icons | `stalker/textures/items/armor/styles/`, `stalker/textures/items/backpacks/styles/`   |
| Motif icons                     | `stalker/textures/items/armor/motives/`, `stalker/textures/items/backpacks/motives/` |

> [!note]
> An individual armor set directory may contain the main model, an arms model (`*_hands.mcsb`), model variants without a helmet and additional textures.
> Style and motif resources are found in `style_*` and `motif_*` subdirectories within the corresponding model directories.

## Characters and NPCs

| Resources                | Path in `modassets/assets/`                                                  |
| :----------------------- | :--------------------------------------------------------------------------- |
| Character models         | `stalkerplayer/`, `highpoly/character.mcsb`, `highpoly/character_hands.mcsb` |
| Player heads             | `stalkerplayer/heads/players/`                                               |
| Unique character heads   | `stalkerplayer/heads/unique/`                                                |
| Generic heads            | `stalkerplayer/heads/universal/`                                             |
| Blessed and zombie heads | `stalkerplayer/heads/blessed/`, `stalkerplayer/heads/zombie/`                |
| Character colliders      | `gloomycore/colliders/`                                                      |
| Body textures            | `stalkerplayer/bodies/`                                                      |
| ARKit resources          | `stalkerplayer/arkit/`                                                       |
| NPC textures             | `customnpcs/textures/entity/`                                                |

### Animations

| Resources                               | Path in `modassets/assets/`                                                                                                                           |
| :-------------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Character models for animations         | `highpoly/character/origin.mcsb`, `highpoly/character/originpov.mcsb`, `highpoly/character/originShnir.mcsb`, `highpoly/character/origintechnar.mcsb` |
| Character animation libraries           | `highpoly/character/animations/`                                                                                                                      |
| First-person animation libraries        | `highpoly/character/animationspov/`                                                                                                                   |
| First-person weapon and item animations | `highpoly/animations/`                                                                                                                                |
| NPC animations                          | `highpoly/character/animationsnpc/`, `customnpcs/anim/`                                                                                               |
| Zombie animations                       | `highpoly/character/animationszombie/`                                                                                                                |
| Shnyr and Tekhnar animations            | `highpoly/character/animationsShnir/`, `highpoly/character/animationstechnar/`                                                                        |
| Animation casts                         | `highpoly/character/casts/`, `highpoly/firstperson/`                                                                                                  |
| Facial animations                       | `highpoly/lipsync/`                                                                                                                                   |
| Head animations                         | `stalkerplayer/head_animations/`                                                                                                                      |
| Main menu animations                    | `stalker/anims/menu/`                                                                                                                                 |

> [!note]
> Facial animations are stored separately from head models.
> The `pack.mcal` libraries in `highpoly/character/animations/` and `highpoly/character/animationspov/` are also found in Patch Assets.

## Mutants

| Resources                      | Path in `modassets/assets/`              |
| :----------------------------- | :--------------------------------------- |
| Mutant models and animations   | `stalkermobs/models/`                    |
| Ragdoll models                 | `ragdolls/models/`                       |
| Mutant nest models for spots   | `customitems/models/blocks/mutant_nest/` |
| Mutant colliders               | `gloomycore/colliders/`                  |
| Mutant loot icons              | `customitems/textures/items/mobs/`       |
| Mutant effects                 | `stalkermobs/textures/particles/`        |
| Mutant sounds                  | `stalkermobs/sound/`                     |
| Mutant behavior configurations | `stalkermobs/configs/`                   |

> [!note]
> Models are organized mainly by creature species, for example `boar/`, `krovosos/` and `snork/`.
> Ragdoll directories use similar species names and also contain models of other entities.

## Artifacts and Anomalies

| Resources                     | Path in `modassets/assets/`          |
| :---------------------------- | :----------------------------------- |
| Artifact models               | `stalker/models/artefacts/`          |
| Anomaly models                | `anomalies/models/`                  |
| Anomaly colliders             | `anomalies/trace/`                   |
| Anomaly and detector textures | `anomalies/textures/`                |
| Artifact icons                | `stalker/textures/items/artefacts/`  |
| Handbook images               | `gloomycore/handbook/img/anomalies/` |
| Artifact effects              | `effects/particles/artefacts/`       |
| Anomaly effects               | `effects/particles/anomalies/`       |
| Artifact sounds               | `stalker/sound/artefact/`            |
| Anomaly sounds                | `anomalies/sound/`                   |

> [!note]
> Artifact models are grouped in part by families such as `electra/`, `jarka/`, `karusel/`, `kisel/`, `puh/`, `puzir/` and `voronka/`.

## Items

| Resources                       | Path in `modassets/assets/`                                                    |
| :------------------------------ | :----------------------------------------------------------------------------- |
| Item models                     | `customitems/models/items/`, `customitems/models/items/misc/`                  |
| Barter item models              | `customitems/models/items/barter/`                                             |
| Quest item models               | `customitems/models/items/quest/`                                              |
| Medical item models             | `stalker/models/items/meds/`                                                   |
| Food and drink models           | `stalker/models/food/`, `stalker/models/items/food/`                           |
| Detector models                 | `weapons/models/weapons/detektor_model/`                                       |
| Wide-range detector models      | `customitems/models/items/misc/wide_range_detectors/`                          |
| Night vision device models      | `customitems/models/items/nvd/`                                                |
| PDA models                      | `customitems/models/items/pda/`                                                |
| Receiver models                 | `customitems/models/items/priemnik/`                                           |
| Module models                   | `customitems/models/items/modules/`                                            |
| Handcuff models                 | `handcuffs/models/`                                                            |
| Key models                      | `customitems/models/items/misc/keys/`                                          |
| Keyholder models                | `customitems/models/items/misc/keyholders/`                                    |
| Container and crate models      | `customitems/models/items/containers/`                                         |
| Case models                     | `shop/models/`, `customitems/models/items/cases/`                              |
| Currency models                 | `currency/models/`                                                             |
| Vinyl record models             | `customitems/models/items/misc/vinyl/`                                         |
| Item icons                      | `customitems/textures/items/`, `stalker/textures/items/`                       |
| Barter item icons               | `customitems/textures/items/barter/`, `customitems/textures/items/barter_old/` |
| Quest item icons                | `customitems/textures/items/quest/`                                            |
| Case icons                      | `customitems/textures/items/lootboxes/`                                        |
| Currency icons                  | `currency/textures/items/`                                                     |
| Equipment part icons            | `customitems/textures/items/parts/`                                            |
| Blueprint part icons            | `customitems/textures/items/schemes/`                                          |
| Barter coupon and voucher icons | `customitems/textures/items/barter_coupons/`                                   |
| Item pack icons                 | `customitems/textures/items/packs/`                                            |
| Crafting item icons             | `stalker/textures/items/craft/`                                                |
| Stash icons                     | `stalker/textures/items/stashes/`                                              |
| Vinyl record icons              | `customitems/textures/items/vinyl/`                                            |
| Medical item sounds             | `stalker/sound/medicaments/`                                                   |
| Food and drink sounds           | `stalker/sound/food/`                                                          |

## Environment and World Objects

| Resources            | Path in `modassets/assets/`                                                                                          |
| :------------------- | :------------------------------------------------------------------------------------------------------------------- |
| World object models  | `customitems/models/blocks/`                                                                                         |
| Game object models   | `gameobjects/models/`                                                                                                |
| Environment objects  | `customitems/models/blocks/la/`, `customitems/models/blocks/decors/`                                                 |
| Furniture            | `customitems/models/blocks/furniture/`, `customitems/models/blocks/mebel/`                                           |
| Vehicles             | `customitems/models/blocks/vehicles/`, `customitems/models/blocks/decors/vehicle/`                                   |
| Railway objects      | `customitems/models/blocks/jd/`                                                                                      |
| Vegetation           | `customitems/models/blocks/trees/`, `customitems/models/blocks/grass/`, `vegetation/models/`, `vegetation/textures/` |
| Lighting fixtures    | `customitems/models/blocks/lamp/`                                                                                    |
| Electrical equipment | `customitems/models/blocks/elprib/`                                                                                  |
| Fences               | `customitems/models/blocks/zabor/`, `customitems/models/blocks/decors/fence/`                                        |
| Doors and windows    | `customitems/models/blocks/decors/doors/`, `customitems/models/blocks/decors/windows/`                               |
| Stairs               | `customitems/models/blocks/stairs/`                                                                                  |
| Pipes                | `customitems/models/blocks/tubes/`                                                                                   |
| Roads                | `customitems/models/blocks/decors/roads/`                                                                            |
| Signs and signposts  | `customitems/models/blocks/signs/`                                                                                   |
| Campfires            | `customitems/models/blocks/campfire/`                                                                                |
| Stashes              | `customitems/models/blocks/stashes/`                                                                                 |
| Searchable objects   | `customitems/models/blocks/objects_looting/`                                                                         |
| Safes                | `customitems/models/blocks/safe/`                                                                                    |
| Quest objects        | `customitems/models/blocks/quest_obj/`, `customitems/models/blocks/quest_botwin/`                                    |
| Dungeon objects      | `customitems/models/blocks/dungeon/`                                                                                 |
| Operation objects    | `customitems/models/blocks/operations/`, `customitems/models/blocks/operations_w/`                                   |
| Event objects        | `customitems/models/blocks/ivent/`, `customitems/models/blocks/ivents/`                                              |
| Colliders            | `customitems/models/trace/`, `gameobjects/trace/`                                                                    |
| Decals               | `customitems/models/blocks/decals/`                                                                                  |

> [!note]
> Objects of the same category may be found in specialized `blocks/` subdirectories as well as in `la/` and `decors/`.
> Object models may have multiple levels of detail (LOD), indicated by suffixes `_lod1`, `_lod2` and so on.

### `la/` Directory

| Resources                           | Path in `modassets/assets/`                                                                                                                                                         |
| :---------------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Building and architectural elements | `customitems/models/blocks/la/buildings_decor/`, `customitems/models/blocks/la/beton/`, `customitems/models/blocks/la/basement_decor/`                                              |
| Fences                              | `customitems/models/blocks/la/chainlink/`, `customitems/models/blocks/la/barbed_wire/`, `customitems/models/blocks/la/slate_fence/`                                                 |
| Furniture                           | `customitems/models/blocks/la/chair/`, `customitems/models/blocks/la/sofa_armchair/`, `customitems/models/blocks/la/stul_and_stol/`, `customitems/models/blocks/la/wooden_shelves/` |
| Household appliances                | `customitems/models/blocks/la/refrigerator/`, `customitems/models/blocks/la/television/`, `customitems/models/blocks/la/vacuum_cleaner/`                                            |
| Books and bookshelves               | `customitems/models/blocks/la/books/`, `customitems/models/blocks/la/book_stacks/`, `customitems/models/blocks/la/bookcase/`                                                        |
| Railway cars                        | `customitems/models/blocks/la/vagon_pass/`                                                                                                                                          |
| Machinery and vehicles              | `customitems/models/blocks/la/sawn_vehicles/`, `customitems/models/blocks/la/t34_85/`, `customitems/models/blocks/la/tiger_e/`                                                      |
| Street lighting                     | `customitems/models/blocks/la/street_flashlight/`                                                                                                                                   |
| Trash                               | `customitems/models/blocks/la/trash/`                                                                                                                                               |

## Blocks and Materials

| Resources                      | Path in `modassets/assets/`                                          |
| :----------------------------- | :------------------------------------------------------------------- |
| Block texture array            | `stalcraft/textures/blockMap.texarr`                                 |
| Encrypted block texture arrays | `stalcraft/textures/blockMap.ta`, `stalcraft/textures/hrblockMap.ta` |
| ProBuilder tool textures       | `probuilder/textures/items/`                                         |
| CTM configurations             | `stalcraft/ctmpatcher/`                                              |
| Sky resources                  | `gloomycore/sky/`                                                    |
| Sky textures (HDRI)            | `gloomycore/sky/hdri/`                                               |

## Hideout

| Resources               | Path in `modassets/assets/`                                             |
| :---------------------- | :---------------------------------------------------------------------- |
| Hideout object models   | `customitems/models/blocks/hideout/`                                    |
| Generators              | `customitems/models/blocks/hideout/generator/`                          |
| Kitchen equipment       | `customitems/models/blocks/hideout/kitchen/`                            |
| Laboratory equipment    | `customitems/models/blocks/hideout/laboratory/`                         |
| Workshop equipment      | `customitems/models/blocks/hideout/workshop/`                           |
| Storage                 | `customitems/models/blocks/hideout/storage/`                            |
| Weapon displays         | `customitems/models/blocks/hideout/weapon_display/`                     |
| Collectible objects     | `customitems/models/blocks/hideout_collectible/`                        |
| Hideout item icons      | `customitems/textures/items/hideout/`                                   |
| Hideout and crafting UI | `stalker/textures/gui/hideout/`, `stalker/textures/gui/hideout_crafts/` |
| Hideout sounds          | `stalker/sound/hideout/`                                                |

## Factions and Clans

| Resources                   | Path in `modassets/assets/`                                      |
| :-------------------------- | :--------------------------------------------------------------- |
| Subdivision object models   | `stalkerclans/models/`, `customitems/models/blocks/clanbazi/`    |
| Subdivision emblem textures | `stalkerclans/textures/logo/`, `stalkerclans/textures/logo-dds/` |
| Subdivision item icons      | `stalkerclans/textures/items/`                                   |
| Session battle icons        | `stalkerclans/battlefields/icons/`                               |
| Subdivision and faction UI  | `stalkerclans/textures/gui/`, `stalker/textures/gui/alliances/`  |
| Subdivision sounds          | `stalkerclans/sound/`, `stalkerclans/stream/`                    |

## Maps and Locations

| Resources                | Path in `modassets/assets/`                            |
| :----------------------- | :----------------------------------------------------- |
| Map tiles                | `pda/map/`                                             |
| Global map               | `pda/global_map/`                                      |
| Tiles of other maps      | `pda/map*/`                                            |
| Map overlays             | `pda/map_overlay/`, `pda/map-sovhoz_overlay/`          |
| Map icons and markers    | `stalker/textures/map/`, `stalker/textures/waypoints/` |
| Location loading screens | `stalker/textures/loadscreen/`                         |
| Handbook images          | `gloomycore/handbook/img/locations/`                   |
| Safe zone scenes         | `stalker/slices/`                                      |

> [!note]
> Tiles of a single map may be spread across multiple asset sources.
> See [Game Assets](Game%20Assets.md) for more details on map resource organization.

## User Interface

| Resources               | Path in `modassets/assets/`                                                      |
| :---------------------- | :------------------------------------------------------------------------------- |
| UI textures             | `stalker/textures/gui/`, `gloomycore/textures/gui/`                              |
| Main menu               | `stalker/textures/gui/mainmenu/`                                                 |
| HUD                     | `stalker/textures/gui/hud/`, `weapons/textures/gui/`                             |
| Inventory               | `stalker/textures/gui/inventory/`                                                |
| Shop                    | `stalker/textures/gui/shop/`, `shop/textures/gui/`                               |
| Barter                  | `stalker/textures/gui/barter/`                                                   |
| Auction                 | `auction/textures/gui/`                                                          |
| Trade                   | `trade/textures/gui/`                                                            |
| Chat                    | `chat/textures/gui/`                                                             |
| PDA                     | `pda/textures/gui/`                                                              |
| Profile customization   | `stalker/textures/gui/customisation/`, `stalcraft/textures/items/customisation/` |
| Battle pass             | `stalker/textures/gui/sbattlepass/`                                              |
| Contracts               | `stalker/textures/gui/contract/`                                                 |
| Operations              | `stalker/textures/gui/operations/`                                               |
| DMZ                     | `stalker/textures/gui/dmz/`, `stalker/textures/gui/dmz_scoreboard/`              |
| Repair and modification | `stalker/textures/gui/repairman/`                                                |
| Modules                 | `stalker/textures/gui/modules/`                                                  |
| Figma resources         | `stalker/figma/`, `stalker/figma_gui/`                                           |
| Fonts                   | `gloomycore/fonts/`, `auction/fonts/`                                            |

## Sound, Music and Voice-over

| Resources                       | Path in `modassets/assets/`                                      |
| :------------------------------ | :--------------------------------------------------------------- |
| Game system and event sounds    | `stalker/sound/`, `stalker/stream/`, `stalker/streamrandom/`     |
| NPC voice lines                 | `customnpcs/music/steven/sounds/`                                |
| Quest voice-over                | `customnpcs/music/quest/`                                        |
| Audio recordings and voice-over | `stalkersounds/music/`                                           |
| Announcer voice lines           | `stalkersounds/stream/annotator/`                                |
| Radio                           | `stalkersounds/stream/radio/`                                    |
| Guitar recordings               | `stalkersounds/stream/guitar_na/`                                |
| Boss fight music                | `stalker/music/bossfight/`, `stalker/stream/bossfight/`          |
| Location ambience               | `stalker/stream/ambience/`, `stalker/sound/closeenvironment/`    |
| Environment object sounds       | `stalker/sound/decor/`                                           |
| Container sounds                | `stalker/sound/containers/`                                      |
| Footstep sounds                 | `stalcraft/sound/step/`, `stalcraft/sound/stepmobs/`             |
| Emission sounds                 | `ejection/sound/`, `ejection/stream/`, `stalker/sound/ejection/` |
| UI and notification sounds      | `gloomycore/sound/`, `stalker/sound/notification/`               |
| FMOD sound banks (AES)          | `gloomycore/banks/`                                              |

> [!note]
> Voice-over and original soundtrack (OST) are stored in encrypted FMOD banks in `gloomycore/banks/`.
> Individual sound resources are available outside the banks, including in `_localized/<language>/`.

## Effects

| Resources           | Path in `modassets/assets/`                                                                                                                            |
| :------------------ | :----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Effect resources    | `effects/particles/`                                                                                                                                   |
| Effect models       | `effects/models/`                                                                                                                                      |
| Effect textures     | `effects/textures/`, `stalker/textures/particles/`, `stalker/textures/new_effects_texture/`                                                            |
| Weapon effects      | `effects/particles/weapons/`, `effects/particles/bullet_hit/`, `effects/particles/grenades/`, `weapons/textures/particles/`, `weapons/textures/flash/` |
| Melee effects       | `effects/particles/melee/`                                                                                                                             |
| Weather effects     | `effects/particles/weather/`                                                                                                                           |
| Water effects       | `effects/particles/water/`                                                                                                                             |
| Lighting effects    | `effects/particles/light/`                                                                                                                             |
| Environment effects | `effects/particles/decoration_particles/`                                                                                                              |

## Text Resources

| Resources                                     | Path in `modassets/assets/`                  |
| :-------------------------------------------- | :------------------------------------------- |
| Game localization files                       | `stalker/lang/`                              |
| UI localization files                         | `gloomycore/lang/`                           |
| NPC subtitles                                 | `customnpcs/subtitles/`, `customnpcs/music/` |
| Subtitles for audio logs and other recordings | `stalker/subtitles/`                         |
| Video subtitles                               | `stalkerguide/video/`                        |

> [!note]
> `.lang` files make it possible to find a localization key by its in-game name and use it to search for related resources.
> Alternative localization files may be located in `_jurisdiction/<jurisdiction>/`.

## Handbook and Codex

| Resources              | Path in `modassets/assets/`                   |
| :--------------------- | :-------------------------------------------- |
| Game handbook articles | `stalkerguide/handbook/articles/`             |
| Codex content          | `stalkerguide/handbook/codex/`                |
| Handbook images        | `gloomycore/handbook/img/`                    |
| Handbook sounds        | `stalkerguide/sound/`, `stalkerguide/stream/` |
| Videos                 | `stalkerguide/video/`                         |

> [!note]
> Handbook articles and codex entries are stored as `.md` files, which may have images and sound resources alongside them.
