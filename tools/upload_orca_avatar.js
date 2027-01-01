#!/usr/bin/env node
// Upload a bot avatar to Orca through the runtime RPC `bots.avatar.upload`.
//
// Orca's CLI has no avatar subcommand and the GUI dialog can be blocked in
// background automation, so the reliable path (tested on Orca for macOS) is to
// call the runtime RPC directly with Electron's bundled Node.
//
// Usage (run from the bot home dir that contains bot.json, e.g. ~/.orca/bots/<bot>):
//   ELECTRON_RUN_AS_NODE=1 /Applications/Orca.app/Contents/MacOS/Orca \
//     tools/upload_orca_avatar.js <avatar.png> [options]
//
// Options:
//   --bot-dir <dir>    Orca bot home directory containing bot.json (default: cwd)
//   --bot-json <file>  explicit bot.json path (overrides --bot-dir)
//   --bot-id <id>      explicit bot id (overrides bot.json)
//   --dry-run          validate the PNG and payload, do not call Orca
//   --client <file>    path to Orca's runtime client.js
//                      (default: /Applications/Orca.app/Contents/Resources/app.asar.unpacked/out/cli/runtime/client.js)
//   -h, --help         show this help
//
// The PNG must be square, 512-2000 px per side, and <= 2 MiB, matching
// shared/bot-avatar.js inside Orca. Never hand-edit bot.json's avatar field:
// only this RPC writes the avatar image and bumps avatarRevision.
'use strict';

const fs = require('fs');
const path = require('path');

const DEFAULT_CLIENT =
  '/Applications/Orca.app/Contents/Resources/app.asar.unpacked/out/cli/runtime/client.js';
const MIN_SIDE = 512;
const MAX_SIDE = 2000;
const MAX_BYTES = 2 * 1024 * 1024; // 2 MiB

function usage(code = 0) {
  const text = fs
    .readFileSync(__filename, 'utf8')
    .split('\n')
    .filter((line) => line.startsWith('//') || line.trim() === '')
    .map((line) => line.replace(/^\/\/ ?/, ''))
    .join('\n');
  (code === 0 ? console.log : console.error)(text.trim());
  process.exit(code);
}

function fail(message) {
  console.error(`error: ${message}`);
  process.exit(1);
}

function parseArgs(argv) {
  const opts = { positional: [] };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    const need = () => {
      if (i + 1 >= argv.length) fail(`missing value for ${arg}`);
      return argv[++i];
    };
    switch (arg) {
      case '-h':
      case '--help':
        usage(0);
        break;
      case '--dry-run':
        opts.dryRun = true;
        break;
      case '--bot-dir':
        opts.botDir = need();
        break;
      case '--bot-json':
        opts.botJson = need();
        break;
      case '--bot-id':
        opts.botId = need();
        break;
      case '--client':
        opts.client = need();
        break;
      default:
        if (arg.startsWith('--')) fail(`unknown option: ${arg}`);
        opts.positional.push(arg);
    }
  }
  return opts;
}

/** Validate PNG signature, IHDR dimensions and file size without external deps. */
function inspectPng(file) {
  const buf = fs.readFileSync(file);
  const sig = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  if (buf.length < 24 || !buf.subarray(0, 8).equals(sig)) {
    fail(`${file}: not a PNG file`);
  }
  if (buf.toString('ascii', 12, 16) !== 'IHDR') {
    fail(`${file}: PNG has no IHDR header`);
  }
  const width = buf.readUInt32BE(16);
  const height = buf.readUInt32BE(20);
  if (width !== height) {
    fail(`${file}: must be square, got ${width}x${height}`);
  }
  if (width < MIN_SIDE || width > MAX_SIDE) {
    fail(`${file}: side ${width}px outside ${MIN_SIDE}-${MAX_SIDE}px`);
  }
  if (buf.length > MAX_BYTES) {
    fail(`${file}: ${(buf.length / 1024 / 1024).toFixed(2)} MiB exceeds 2 MiB limit`);
  }
  return { buffer: buf, width, height, bytes: buf.length };
}

function resolveBotId(opts) {
  if (opts.botId) return { id: opts.botId, source: '--bot-id' };
  const botJson = opts.botJson
    ? path.resolve(opts.botJson)
    : path.join(path.resolve(opts.botDir || process.cwd()), 'bot.json');
  if (!fs.existsSync(botJson)) {
    fail(`bot.json not found at ${botJson}; pass --bot-dir or --bot-json`);
  }
  let data;
  try {
    data = JSON.parse(fs.readFileSync(botJson, 'utf8'));
  } catch (err) {
    fail(`cannot parse ${botJson}: ${err.message}`);
  }
  if (!data.id) fail(`${botJson} has no "id" field`);
  return { id: data.id, source: botJson, name: data.name, revision: data.avatarRevision };
}

function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.positional.length !== 1) usage(2);
  const pngPath = path.resolve(opts.positional[0]);
  if (!fs.existsSync(pngPath)) fail(`PNG not found: ${pngPath}`);

  const png = inspectPng(pngPath);
  const bot = resolveBotId(opts);
  const summary = {
    botId: bot.id,
    botName: bot.name,
    botHome: bot.source,
    png: pngPath,
    dimensions: `${png.width}x${png.height}`,
    bytes: png.bytes,
    avatarRevision: bot.revision,
  };

  if (opts.dryRun) {
    console.log(JSON.stringify({ dryRun: true, ...summary, payloadBytes: Math.ceil((png.bytes * 4) / 3) }, null, 2));
    return;
  }

  const clientPath = opts.client || DEFAULT_CLIENT;
  if (!fs.existsSync(clientPath)) {
    fail(`Orca runtime client not found at ${clientPath}; pass --client <path> ` +
      `or run with ELECTRON_RUN_AS_NODE=1 /Applications/Orca.app/Contents/MacOS/Orca`);
  }
  let RuntimeClient;
  try {
    ({ RuntimeClient } = require(clientPath));
  } catch (err) {
    fail(`cannot load Orca runtime client: ${err.message}`);
  }

  const payload = { botId: bot.id, png: png.buffer.toString('base64') };
  new RuntimeClient()
    .call('bots.avatar.upload', payload)
    .then((r) => {
      console.log(JSON.stringify({ uploaded: true, ...summary, result: r && r.result }, null, 2));
      console.log(
        'Verify: bot.json should now show avatar "upload:<hash>", avatarRevision incremented, ' +
        'and Orca should write avatar.png into the bot home.'
      );
    })
    .catch((err) => {
      console.error(`error: ${err && err.message ? err.message : err}`);
      if (err && err.data) console.error(JSON.stringify(err.data));
      process.exit(1);
    });
}

main();
