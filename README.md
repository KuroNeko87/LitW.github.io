# Life in the Woods: Rewilded, the handbook

The documentation website of the Minecraft 1.20.1 pack **Life in the Woods: Rewilded** and its **Adventure Edition**, with a section for the coming 1.21.1 edition.

**Read it here: https://kuroneko87.github.io/LitW.github.io/**

This repository holds the website only. It has no mods, no pack files and no source code of the pack. The pack is a private project without a public download.

## Work on it

Node 22.12 or newer.

```sh
npm ci
npm run dev      # look at it while writing
npm run build    # writes dist/
npm run check    # links, duplicates, missing facts, stale data, private details
```

A push to `main` builds, checks and publishes it (`.github/workflows/deploy.yml`). If the check finds a fault, the old site stays online.

## What lies where

| | Contents | Who writes it |
|---|---|---|
| `src/content/docs/` | Handbooks and guides, one file for each page | By hand |
| `data/mods.txt` | One line for each mod: project page, category, a sentence | By hand |
| `data/integrations.json` | The catalogue of integrations | By hand |
| `data/configuration.json` | Changed settings with reasons | By hand |
| `public/data/*.json` | Reference tables | `npm run generate` |
| `public/data/coverage.json` | Coverage report | `npm run generate` |
| `src/generated/` | Facts for the mod pages, counts | `npm run generate` |
| `src/components/`, `src/pages/`, `src/styles/` | Presentation | By hand |
| `public/img/` | Own pixel art, maps, one screenshot | By hand |

Never edit generated files. Change their source and run the generator.

## After an update of the pack

The generator needs the private workspace of the pack and the installed mod files, so only the maintainer can run it. Python 3.11 or newer.

```sh
npm run generate -- --workspace <pack workspace> --jars <folder with the installed mods> --vanilla <game data> --forge <Forge data>
```

1. If a mod is new, the generator stops and names it. Give it a line in `data/mods.txt`:
   `mod id | m project-slug (Modrinth) or c project-slug (CurseForge) or - | category | further categories | what it does here`
2. Describe new work in `data/integrations.json`, changed settings in `data/configuration.json`. The coverage report names mods whose data the pack changes but that no entry mentions.
3. Update `src/content/docs/project/changelog.mdx`, `about/status.mdx` and the version numbers in `about/editions.mdx` and `technical/mod.mdx`.
4. Mods that are installed but not joined to anything yet are listed in `NEW_UNINTEGRATED` in `scripts/generate.py`.
5. `npm test` builds and checks everything.

Only facts leave the workspace: names, numbers and our own notes. No textures, code, structures or texts of other mods.

The tables of the 1.21.1 edition (`public/data/1211-*.json`) come from `scripts/generate_1211.py`, which reads what the pack's test server writes. Its pages are in `src/content/docs/1211/`.

## Screenshots

Put pictures taken **in this pack** into `public/img/shots/` as WebP, 16:9, about 1600 pixels wide. `farm.webp`, `kitchen.webp`, `town.webp` and `obelisk.webp` replace the marked places on the start page by themselves. On other pages use `<Shot name="..." what="..." />`.

## Links in texts

Write them from the top of the site, such as `/handbook/farming/`. The build adds `/LitW.github.io` in front, because this is a project site and not the root of the account.

## Contributing, licence, credits

[CONTRIBUTING.md](CONTRIBUTING.md), [LICENSE.md](LICENSE.md), [credits](https://kuroneko87.github.io/LitW.github.io/project/credits/).
