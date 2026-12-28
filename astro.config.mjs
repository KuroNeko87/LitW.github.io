import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import { unified } from '@astrojs/markdown-remark';

// The repository is a project site, not the account's root site: everything lives below /LitW.github.io/.
const base = '/LitW.github.io';
const page = (label, link) => ({ label, link });
/** In text files a link starts with / and means the top of this site. Here it gets the base in front, HTML inside MDX included. */
const withBase = () => (tree) => {
  const fix = (v) => (typeof v === 'string' && v.startsWith('/') && !v.startsWith('//') && !v.startsWith(base + '/') ? base + v : v);
  const walk = (n) => {
    for (const k of ['href', 'src']) if (n.properties?.[k]) n.properties[k] = fix(n.properties[k]);
    if (/^mdxJsx/.test(n.type) && /^[a-z]/.test(n.name ?? '')) for (const a of n.attributes ?? []) if (['href', 'src'].includes(a.name)) a.value = fix(a.value);
    n.children?.forEach(walk);
  };
  walk(tree);
};

export default defineConfig({
  site: 'https://kuroneko87.github.io',
  base,
  trailingSlash: 'always',
  markdown: { processor: unified({ rehypePlugins: [withBase] }) },
  integrations: [
    starlight({
      title: 'Rewilded',
      description: 'The handbook of Life in the Woods: Rewilded and its Adventure Edition.',
      favicon: '/favicon.svg',
      logo: { src: './src/assets/mark.svg', alt: '' },
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/KuroNeko87/LitW.github.io' }],
      editLink: { baseUrl: 'https://github.com/KuroNeko87/LitW.github.io/edit/main/' },
      customCss: ['@fontsource/alegreya/500.css', '@fontsource/alegreya/700.css', '@fontsource/alegreya/500-italic.css', '@fontsource/alegreya-sans/400.css', '@fontsource/alegreya-sans/500.css', '@fontsource/alegreya-sans/700.css', '@fontsource/alegreya-sans/400-italic.css', './src/styles/handbook.css'],
      components: { PageTitle: './src/components/PageTitle.astro', Footer: './src/components/Footer.astro' },
      // One root language now. Add entries here and a folder per language in src/content/docs to translate.
      locales: { root: { label: 'English', lang: 'en' } },
      tableOfContents: { minHeadingLevel: 2, maxHeadingLevel: 3 },
      sidebar: [
        { label: 'Welcome', items: [page('What Rewilded is', '/about/philosophy/'), page('The two editions', '/about/editions/'), page('Project status', '/about/status/')] },
        { label: 'Getting started', items: [page('Installation', '/start/installation/'), page('Your first world', '/start/first-world/'), page('Keys', '/start/keys/'), page('Updating and backups', '/start/updating/')] },
        { label: 'Player handbook', items: [page('Survival', '/handbook/survival/'), page('Farming', '/handbook/farming/'), page('Food and cooking', '/handbook/cooking/'), page('Food quality', '/handbook/quality/'), page('Animals and fishing', '/handbook/animals/'), page('Leather and clothing', '/handbook/clothing/'), page('Smithing', '/handbook/smithing/'), page('Storage and travel', '/handbook/storage/'), page('Building and decoration', '/handbook/building/')] },
        { label: 'Economy', items: [page('Money and markets', '/economy/money/'), page('Earning a living', '/economy/earning/'), page('Bounty boards', '/economy/bounties/')] },
        { label: 'Adventure handbook', items: [page('Combat', '/adventure/combat/'), page('Classes and magic', '/adventure/magic/'), page('Monsters', '/adventure/monsters/'), page('Contracts', '/adventure/contracts/'), page('Dungeons and obelisks', '/adventure/dungeons/'), page('Finds in chests', '/adventure/loot/')] },
        { label: 'World and exploration', items: [page('How the world is made', '/world/generation/'), page('Landscapes', '/world/biomes/'), page('Towns, ruins and dungeons', '/world/structures/'), page('Buildings with many stones', '/world/palette/')] },
        { label: 'References', items: [page('All mods', '/mods/'), page('Weapons and armour', '/reference/gear/'), page('Food and drink', '/reference/foods/'), page('Prices', '/reference/prices/'), page('Crops', '/reference/crops/'), page('Fish seasons', '/reference/fish/'), page('Clothing and warmth', '/reference/clothing/'), page('Recipes changed', '/reference/recipes/'), page('Contracts', '/reference/contracts/'), page('Monsters and coins', '/reference/monsters/')] },
        { label: 'Integrations', items: [page('Catalogue', '/integrations/'), page('Configuration', '/technical/configuration/'), page('How things are joined', '/technical/architecture/'), page('LitW Integration mod', '/technical/mod/'), page('Data and scripts', '/technical/data/'), page('Testing', '/technical/testing/')] },
        { label: 'Minecraft 1.21.1', items: [page('Where it stands', '/1211/'), page('Mods', '/1211/mods/'), page('Integrations', '/1211/integrations/'), page('Coverage', '/1211/coverage/'), page('Food and drink', '/1211/foods/'), page('Prices', '/1211/prices/'), page('Weapons and armour', '/1211/gear/'), page('Clothing', '/1211/clothing/'), page('Monsters', '/1211/monsters/'), page('Crops', '/1211/crops/'), page('Buildings', '/1211/structures/'), page('Changes and known issues', '/1211/changes/')] },
        { label: 'Project', items: [page('Changelog', '/project/changelog/'), page('Development history', '/project/history/'), page('Troubleshooting', '/project/troubleshooting/'), page('Questions and answers', '/project/faq/'), page('Credits', '/project/credits/'), page('About this website', '/project/website/')] },
      ],
    }),
  ],
});
