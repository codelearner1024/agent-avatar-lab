// Upload this bot's avatar through the Orca runtime RPC (bots.avatar.upload).
// Run from the bot home dir so bot.json resolves:
//   ELECTRON_RUN_AS_NODE=1 /Applications/Orca.app/Contents/MacOS/Orca upload-avatar.js <square.png> < /dev/null
//   (original Claude upload helper; a pre-validating generic version lives in tools/upload_orca_avatar.js)
const fs = require('fs');
const { RuntimeClient } = require('/Applications/Orca.app/Contents/Resources/app.asar.unpacked/out/cli/runtime/client.js');

const botId = JSON.parse(fs.readFileSync('bot.json', 'utf8')).id;
const png = fs.readFileSync(process.argv[2]).toString('base64');

new RuntimeClient().call('bots.avatar.upload', { botId, png })
  .then(r => console.log(JSON.stringify({ avatar: r.result.bot.avatar, avatarRevision: r.result.bot.avatarRevision })))
  .catch(e => { console.error(e.message || e, e.data || ''); process.exit(1); });
