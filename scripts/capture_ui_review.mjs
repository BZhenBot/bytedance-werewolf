import { spawn } from 'node:child_process';
import { mkdir, writeFile } from 'node:fs/promises';

const chromePath = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const frontendUrl = 'http://localhost:3001';
const apiBase = 'http://127.0.0.1:8010';
const debugPort = 9223;
const outDir = '/private/tmp/werewolf-ui-review-loop-p4';

const delay = (ms) => new Promise(resolve => setTimeout(resolve, ms));

async function waitForJson(url, timeoutMs = 10000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const response = await fetch(url);
      if (response.ok) return response.json();
    } catch {
      // Chrome may still be starting.
    }
    await delay(150);
  }
  throw new Error(`Timed out waiting for ${url}`);
}

function connectCdp(webSocketDebuggerUrl) {
  const socket = new WebSocket(webSocketDebuggerUrl);
  let nextId = 1;
  const pending = new Map();

  socket.addEventListener('message', event => {
    const message = JSON.parse(event.data);
    if (!message.id || !pending.has(message.id)) return;
    const { resolve, reject } = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) reject(new Error(message.error.message));
    else resolve(message.result || {});
  });

  const ready = new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true });
    socket.addEventListener('error', reject, { once: true });
  });

  const send = async (method, params = {}) => {
    await ready;
    const id = nextId++;
    socket.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => {
      pending.set(id, { resolve, reject });
      setTimeout(() => {
        if (!pending.has(id)) return;
        pending.delete(id);
        reject(new Error(`CDP timeout: ${method}`));
      }, 15000);
    });
  };

  return { send, close: () => socket.close() };
}

async function openTab() {
  let tabInfo;
  try {
    const response = await fetch(`http://127.0.0.1:${debugPort}/json/new?${encodeURIComponent(frontendUrl)}`, {
      method: 'PUT',
    });
    tabInfo = await response.json();
  } catch {
    const tabs = await waitForJson(`http://127.0.0.1:${debugPort}/json/list`);
    tabInfo = tabs[0];
  }
  if (!tabInfo?.webSocketDebuggerUrl) throw new Error('No CDP tab websocket URL');
  return connectCdp(tabInfo.webSocketDebuggerUrl);
}

async function preparePage(cdp, gameId, metrics) {
  await cdp.send('Emulation.setDeviceMetricsOverride', metrics);
  await cdp.send('Page.enable');
  await cdp.send('Runtime.enable');
  await cdp.send('Page.navigate', { url: frontendUrl });
  await delay(1200);
  await cdp.send('Runtime.evaluate', {
    expression: `window.localStorage.setItem('werewolf.lastGameId', ${JSON.stringify(gameId)}); window.location.reload();`,
    awaitPromise: false,
  });
  await delay(2500);
  for (let i = 0; i < 20; i += 1) {
    const result = await cdp.send('Runtime.evaluate', {
      expression: `Boolean(document.querySelector('[data-testid="game-table"]'))`,
      returnByValue: true,
    });
    if (result.result?.value) return;
    await delay(300);
  }
  throw new Error('Game table did not render');
}

async function inspectLayout(cdp) {
  const result = await cdp.send('Runtime.evaluate', {
    returnByValue: true,
    expression: `(() => {
      const seats = [...document.querySelectorAll('[data-testid="player-seat"]')]
        .filter(el => {
          const style = getComputedStyle(el);
          const rect = el.getBoundingClientRect();
          return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
        })
        .map(el => {
          const rect = el.getBoundingClientRect();
          return { text: el.innerText.slice(0, 60), x: rect.x, y: rect.y, w: rect.width, h: rect.height };
        });
      const overlaps = [];
      for (let i = 0; i < seats.length; i += 1) {
        for (let j = i + 1; j < seats.length; j += 1) {
          const a = seats[i], b = seats[j];
          const x = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x));
          const y = Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
          if (x * y > 80) overlaps.push([i + 1, j + 1, Math.round(x * y)]);
        }
      }
      return {
        seatCount: seats.length,
        overlaps,
        tableVisible: Boolean(document.querySelector('[data-testid="game-table"]')),
        bodyWidth: document.documentElement.clientWidth,
        bodyHeight: document.documentElement.clientHeight,
      };
    })()`,
  });
  return result.result?.value;
}

async function openPredictionTab(cdp) {
  await cdp.send('Runtime.evaluate', {
    expression: `(() => {
      const buttons = [...document.querySelectorAll('button')];
      const predictionButton = buttons.find(button => button.innerText.includes('预测'));
      if (predictionButton) predictionButton.click();
      return Boolean(predictionButton);
    })()`,
    returnByValue: true,
  });
  await delay(500);
}

async function inspectPrediction(cdp) {
  const result = await cdp.send('Runtime.evaluate', {
    returnByValue: true,
    expression: `(() => {
      const panel = document.querySelector('[data-testid="prediction-panel"]');
      if (!panel) return { visible: false };
      const text = panel.innerText;
      return {
        visible: true,
        hasWolfPick: text.includes('猜 4 名狼人'),
        hasWinnerPick: text.includes('猜胜方'),
        hasDeathPick: text.includes('猜今晚死亡玩家'),
        buttonCount: panel.querySelectorAll('button').length,
      };
    })()`,
  });
  return result.result?.value;
}

async function capture(cdp, fileName) {
  const screenshot = await cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true });
  const filePath = `${outDir}/${fileName}`;
  await writeFile(filePath, Buffer.from(screenshot.data, 'base64'));
  return filePath;
}

async function main() {
  await mkdir(outDir, { recursive: true });
  const createResponse = await fetch(`${apiBase}/api/games`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ player_count: 12 }),
  });
  if (!createResponse.ok) throw new Error(`Create game failed: ${createResponse.status}`);
  const { game_id: gameId } = await createResponse.json();

  const chrome = spawn(chromePath, [
    '--headless=new',
    `--remote-debugging-port=${debugPort}`,
    `--user-data-dir=/private/tmp/werewolf-chrome-profile-${Date.now()}`,
    '--no-first-run',
    '--disable-gpu',
    '--window-size=1440,1100',
    'about:blank',
  ], { stdio: 'ignore' });

  try {
    await waitForJson(`http://127.0.0.1:${debugPort}/json/version`);
    const cdp = await openTab();
    await preparePage(cdp, gameId, {
      width: 1440,
      height: 1100,
      deviceScaleFactor: 1,
      mobile: false,
    });
    const desktopLayout = await inspectLayout(cdp);
    const desktopPath = await capture(cdp, 'desktop-game-table.png');
    await openPredictionTab(cdp);
    const predictionLayout = await inspectPrediction(cdp);
    const predictionPath = await capture(cdp, 'desktop-prediction-panel.png');

    await preparePage(cdp, gameId, {
      width: 390,
      height: 900,
      deviceScaleFactor: 2,
      mobile: true,
    });
    const mobileLayout = await inspectLayout(cdp);
    const mobilePath = await capture(cdp, 'mobile-game-table.png');
    cdp.close();

    console.log(JSON.stringify({
      gameId,
      desktopPath,
      predictionPath,
      mobilePath,
      desktopLayout,
      predictionLayout,
      mobileLayout,
    }, null, 2));
  } finally {
    chrome.kill('SIGTERM');
  }
}

main().catch(error => {
  console.error(error);
  process.exit(1);
});
