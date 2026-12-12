# Estat i feina pendent (totes les extensions)

Actualitzat el 12-12-2026 (neteja de branques feta). Aquest és el document **mestre**; si tanqueu o obriu alguna cosa, poseu-ho aquí al dia.

## Les extensions

| Extensió | Carpeta | Repositori | Versió publicada |
|---|---|---|---|
| Render Studio | `render_studio/` | `moominot/ingetrazo-render-studio` | 0.30.5 (el `main` porta a sobre els canvis del PR #12, sense versió nova) |
| Render Studio Library | `asset_manager/` | `moominot/ingetrazo-skp-dc-import` | 0.8.0 |
| Components dinàmics | `dc_tools/` | el mateix | 0.3.9 |
| Fitxers .skp | `skp_dc_import/` | el mateix | 0.8.1 |

Als dos repositoris, `main` és la branca bona.

## Render Studio dins IngeTrazo

- Des d'IngeTrazo 0.6.5 (9-12-2026) Render Studio hi ve inclòs i és el render principal (issue #9). El repositori continua sent on es desenvolupa; cada versió nova la porta IngeTrazo.
- El PR #12 (còpia de la 0.6.6, versió 0.30.5.1: **Highlights**, balanç de blancs en kelvin a la vista simple, **Horizon** amb foto pròpia) és fusionat. Proves a `tests/test_highlights_offline.py`. Sense provar dins Blender (compositor amb cel transparent).
- `layouts.BASIC` ha passat a 3: qui tingués una vista simple desada torna a la nova per defecte.
- Pendent a l'issue #9: respondre si la Render Studio Library entra en els plans d'integració.
- Tancats: #8 (Match Photo, arreglat a la 0.30.1) i #11 (panell construït quan cal, a la 0.30.5).
- Branques: el 12-12-2026 s'han esborrat a GitHub totes les fusionades i les superades de Render Studio, de la Library/dc_tools i del catàleg (49 remotes) i les locals que en depenien. També la descartada `wip/bento-panel-2026-11-25`. Al repositori només queda `main`. Als clons locals, `preview-improvement-plan` encara és a la carpeta `rs-preview-plan` (només local).

## Al `main` sense publicar (12-12-2026, proves pendents)

Tot és a `main` però **no hi ha versió nova** (la publicada continua sent la 0.30.5). Falta provar-ho dins IngeTrazo abans de publicar.

- **Retoc per distància**: pestanya Sortida ▸ «Guarda les distàncies»; Blender desa `<imatge>.depth.npz` (profunditat i, amb vidre, la profunditat que s'atura al vidre). La finestra final té la targeta «Distància»: boira, desenfocament, zona nítida, botó Focus (clic a la imatge) i cel nou. Codi a `render_studio/depth_fx.py`; proves `test_depth_fx_offline`, `test_depth_window_offline`, `test_depth_blender` i `test_depth_job_blender` (aquestes dues amb Blender). Idea de fons: les passades del PR #1817 del nucli (només és una idea; no depèn d'aquell PR).
- **Botó Focus al grup Càmera** del tauler: un clic a la vista prèvia posa el punt focal a la distància del model clicat.
- **Profunditat de camp**: el control vol dir el mateix desenfocament a qualsevol distància (abans era quasi invisible). Els dibuixos que tinguin un valor guardat es veuran més desenfocats que abans.
- **Descarregar Blender amb un clic** (caixa «cal Blender» i grup «Blender» a Expert): descarrega el Blender portàtil oficial amb comprovació SHA-256.
- **Material del terra** a la vista simple només amb el terra «Custom» (`layouts.BASIC` puja a 4: qui tingui una vista simple desada torna a la nova).
- Sense provar: vista prèvia en viu amb el desenfocament nou, model gran, imatges de 4000 px de punta a punta, i Highlights combinats amb el retoc per distància.
- Només al repositori de Render Studio: res al nucli.

## Peticions obertes (comproveu-ne l'estat abans de fer res)

- Catàleg `ingelibre/ingetrazo-extensions`: la petició de Render Studio 0.30.0 (les de 0.29.0, Library 0.8.0 i dc_tools 0.3.9 es varen acceptar el 27-11-2026).
- IngeTrazo `ingelibre/ingetrazo`: **#1612** (Cut Opening: triar el pla enrasat amb la paret) i **#1590** (treure la marca a la secció que talla mostra el model sencer). Quan #1612 s'accepti, cal revisar `dc_tools`.
- `vicc3d/dispersa-ingetrazo` **#1** (extensió d'un altre autor): selecció ràpida en models grans.
- Ja acceptades: `ingelibre/ingetrazo` #1497 (traducció al català) i `iamahsanmehmood/openskp` #530.

## Feina que no és a `main` (branques de còpia)

Són còpies de feina de l'ordinador local, **sense revisar ni provar**. No les fusioneu senceres: trieu-ne el que calgui.

| Repositori | Branca | Què és |
|---|---|---|
| ingetrazo-skp-dc-import | `wip/local-dc-tools-0.3.6-uncommitted-2026-11-25` | **revisada: no hi queda res a recuperar** (el codi ja és a `main`; les proves que hi faltaven hi van entrar amb el PR #20) |
| ingetrazo-skp-dc-import | `wip/library-redesign-folder-2026-11-25` | **revisada: no hi queda res a recuperar** (esborrany anterior a la 0.8.0) |
| moominot/ingetrazo (*fork*) | `wip/wheel-guard-2026-11-25` | correcció del nucli perquè la roda no canviï valors (incidència #1483). Abans d'obrir cap PR, cal el vistiplau de l'usuari. Proves a mitges: les específiques passaven; no consta el resultat de la bateria sencera |
| moominot/openskp (*fork*) | `feat/instanced-definition-attribute-dictionaries` | atributs de definició a l'escena instanciada. L'usuari vol fer-ne una proposta més endavant (importar .skp sense aplanar) |

## Render Studio: després de la 0.30.0

- Provar-ho a fons dins el programa (tema fosc, finestres estretes: les mostres tenen amplada fixa; Materials, Llums i vista prèvia oberts alhora).
- Les mostres no s'han comparat amb el render final i encara tenen una llum pròpia per afinar. Decidir si es treu l'esbós de la llum.
- Desar configuracions amb nom a les finestres (ara només hi ha «Vista per defecte»).
- Les icones noves són només a Render Studio; `icons.py` hauria de ser igual a totes les extensions.
- La detecció de l'acabat del nucli llegeix «Marès» com a aigua (li falten lletres accentuades): correcció preparada per proposar a IngeTrazo, encara no enviada.
- Les captures del `README` de les finestres de Materials i Llums són les d'abans.
- Les traduccions als 18 idiomes que no són català ni castellà no les ha revisades cap parlant.

## Render Studio: pendent

Pla complet: [pla-render-studio.md](pla-render-studio.md). Pla de la vista prèvia en directe: [../preview-plan.md](../preview-plan.md) (P9 fet, la resta pendent de decidir).

- Aplicar el criteri de l'**ull i la vista bàsica** a Principal i Estil (a Entorn i Secció ja hi és).
- **Icones** davant el nom de cada grup: les targetes ja en tenen; comproveu que no en falti cap.
- **Fase 6**, blocs que falten: superfície d'un color i lux; gruix de la trama d'ombra, intensitat sobre color pla, aquarel·la, distància de la boirina i sol del panorama.
- El botó d'ajuda «?» de la capçalera es veu massa fluix.
- Potser reanomenar «Què renderitzar» a «Què es captura».
- El color i la trama de les **ombres** no es comporten com s'esperava: cal una imatge d'exemple abans de redissenyar-ho.
- El text llarg de l'ajuda només és en anglès, català i castellà.
- Algunes captures del `README` són antigues.
- Sense provar dins el programa: a la vista prèvia, desplaçar amb Maj i amb el botó central; a la 0.29.0 instal·lada des del `.zip`, les traduccions noves.

## Render Studio Library: pendent

- La captura del catàleg (`screenshots/asset_manager.webp`) encara mostra les cinc pestanyes antigues.
- `tests_su/test_asset_manager_library.py` falla «and the simple picture beside it» (també passava abans de la 0.8.0).
- Idea apuntada, no començada: que el *stand-in* sigui un concepte del nucli (vegeu `docs/estat/NOTES-TECNIQUES.md` del repositori de la Library).

## Components dinàmics i .skp: pendent

- `dc_tools` encara no té la protecció de la roda del ratolí.
- Els textos nous del pla de tall de `dc_tools` només són en català i castellà; traduïu-los quan #1612 s'accepti.
- De l'altre programa d'origen: importar el sol (pla acordat, no fet) i la resta de dades dels objectes de biblioteca (vegeu les notes tècniques).
- Proposta a openSKP (branca del *fork*, més amunt).

## Altres

- L'extensió temporal que instal·lava la traducció catalana ja no cal si la versió d'IngeTrazo instal·lada porta el català (#1497 acceptada).
- Congelacions amb models molt grans: vegeu les notes tècniques i `tools/gc_tune/` (repositori de la Library).
- Esborrany d'incidència no publicat sobre la triangulació de cares al nucli: només és a l'ordinador local.
