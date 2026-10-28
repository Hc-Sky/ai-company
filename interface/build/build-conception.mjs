import {build} from 'esbuild';
import {fileURLToPath} from 'node:url';
const root = fileURLToPath(new URL('../../',import.meta.url));
await build({
  entryPoints:[root+'interface/src/conception-office.ts'],
  bundle:true,
  format:'iife',
  target:'es2020',
  outfile:root+'interface/conception/office.js',
  legalComments:'inline',
  banner:{js:'/* Pixel Agents engine: MIT, Copyright (c) 2026 Pablo De Lucca. See /atelier/pixel/LICENSE.txt and NOTICE.txt. Isolated illustrative design prototype: L’Atelier. No live mission API. */'},
});
