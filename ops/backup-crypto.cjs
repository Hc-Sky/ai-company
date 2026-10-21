// Authenticated streaming encryption. The key is never embedded in the archive.
const fs = require('node:fs');
const crypto = require('node:crypto');
const { pipeline } = require('node:stream/promises');
async function main() {
  const [mode, input, output, keyPath] = process.argv.slice(2);
  if (!['encrypt', 'decrypt'].includes(mode) || !keyPath) throw Error('Invalid arguments');
  const key = fs.readFileSync(keyPath);
  if (key.length !== 32) throw Error('Invalid key');
  const magic = Buffer.from('AICBACK1');
  if (mode === 'encrypt') {
    const iv = crypto.randomBytes(12);
    const aad = Buffer.concat([magic, iv]);
    const fd = fs.openSync(output, 'wx', 0o600);
    try {
      fs.writeSync(fd, Buffer.concat([aad, Buffer.alloc(16)]));
      const cipher = crypto.createCipheriv('aes-256-gcm', key, iv);
      cipher.setAAD(aad);
      await pipeline(fs.createReadStream(input), cipher, fs.createWriteStream(output, { fd, start: 36, autoClose: false }));
      fs.writeSync(fd, cipher.getAuthTag(), 0, 16, 20);
      fs.fsyncSync(fd);
    } finally { fs.closeSync(fd); }
  } else {
    if (fs.existsSync(output)) throw Error('Output already exists');
    const fd = fs.openSync(input, 'r');
    const header = Buffer.alloc(36);
    try { if (fs.readSync(fd, header, 0, 36, 0) !== 36) throw Error('Invalid header'); }
    finally { fs.closeSync(fd); }
    if (!header.subarray(0, 8).equals(magic)) throw Error('Invalid format');
    const partial = output + '.partial';
    const decipher = crypto.createDecipheriv('aes-256-gcm', key, header.subarray(8, 20));
    decipher.setAAD(header.subarray(0, 20));
    decipher.setAuthTag(header.subarray(20, 36));
    try {
      await pipeline(fs.createReadStream(input, { start: 36 }), decipher,
        fs.createWriteStream(partial, { flags: 'wx', mode: 0o600 }));
      fs.renameSync(partial, output);
    } catch (error) {
      try { fs.unlinkSync(partial); } catch {}
      throw error;
    }
  }
}
main().catch(() => { process.stderr.write('Backup encryption or authentication failed.\n'); process.exitCode = 1; });
