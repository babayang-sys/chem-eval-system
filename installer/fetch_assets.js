// Downloads the front-end dependencies so the installed app works offline.
const fs = require('fs');
const path = require('path');

const BASE = path.join(__dirname, 'app', 'assets');
const JOBS = [
  { url: 'https://cdn.tailwindcss.com', out: 'tailwind.js' },
  { url: 'https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.js', out: 'chart.umd.js' },
  { url: 'https://cdn.jsdelivr.net/npm/xlsx@0.18.5/dist/xlsx.full.min.js', out: 'xlsx.full.min.js' },
  { url: 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css', out: 'fontawesome/css/all.min.css' },
  { url: 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/webfonts/fa-solid-900.woff2', out: 'fontawesome/webfonts/fa-solid-900.woff2' },
  { url: 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/webfonts/fa-regular-400.woff2', out: 'fontawesome/webfonts/fa-regular-400.woff2' },
  { url: 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/webfonts/fa-brands-400.woff2', out: 'fontawesome/webfonts/fa-brands-400.woff2' },
];

async function download(job) {
  const dest = path.join(BASE, job.out);
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  const res = await fetch(job.url, { redirect: 'follow' });
  if (!res.ok) throw new Error(`${job.url} -> HTTP ${res.status}`);
  const buf = Buffer.from(await res.arrayBuffer());
  fs.writeFileSync(dest, buf);
  console.log(`ok ${job.out} ${(buf.length / 1024).toFixed(1)} KB`);
  return { out: job.out, size: buf.length };
}

(async () => {
  const results = [];
  for (const job of JOBS) {
    try {
      results.push(await download(job));
    } catch (e) {
      console.log('FAIL', job.url, e.message);
    }
  }
  console.log('done', results.length, '/', JOBS.length);
})();
