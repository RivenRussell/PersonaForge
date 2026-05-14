import { spawn } from "node:child_process";
import { once } from "node:events";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = resolve(root, "..");
const python = "D:\\Anaconda\\envs\\personaforge\\python.exe";
const processes = [];

async function main() {
  let backend;
  let frontend;

  try {
    backend = start(
      "backend",
      python,
      [
        "-m",
        "uvicorn",
        "personaforge.main:create_app",
        "--factory",
        "--host",
        "127.0.0.1",
        "--port",
        "8000"
      ],
      {
        cwd: root,
        env: {
          ...process.env,
          PERSONAFORGE_TEST_MODE: "1",
          PYTHONPATH: resolve(repoRoot, "backend")
        }
      }
    );

    frontend = start(
      "frontend",
      process.execPath,
      [resolve(root, "node_modules/vite/bin/vite.js"), "--host", "127.0.0.1", "--port", "5173"],
      {
        cwd: root,
        env: {
          ...process.env,
          VITE_API_BASE_URL: "http://127.0.0.1:8000"
        }
      }
    );

    await Promise.all([
      waitForUrl("http://127.0.0.1:8000/health"),
      waitForUrl("http://127.0.0.1:5173")
    ]);

    const code = await runPlaywright();
    process.exitCode = code;
  } finally {
    if (frontend) {
      await stop(frontend);
    }
    if (backend) {
      await stop(backend);
    }
  }
}

function start(name, command, args, options) {
  const child = spawn(command, args, {
    ...options,
    stdio: ["ignore", "pipe", "pipe"],
    windowsHide: true
  });
  processes.push(child);
  child.stdout.on("data", (chunk) => process.stdout.write(`[${name}] ${chunk}`));
  child.stderr.on("data", (chunk) => process.stderr.write(`[${name}] ${chunk}`));
  child.on("exit", (code) => {
    if (code !== null && code !== 0) {
      process.stderr.write(`[${name}] exited with ${code}\n`);
    }
  });
  return child;
}

async function waitForUrl(url) {
  const deadline = Date.now() + 120_000;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url);
      if (response.ok) {
        return;
      }
    } catch {
      // Retry until deadline.
    }
    await new Promise((resolveWait) => setTimeout(resolveWait, 500));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

async function runPlaywright() {
  const child = spawn(process.execPath, [
    resolve(root, "node_modules/playwright/cli.js"),
    "test",
    "--config=playwright.config.ts",
    "--workers=1"
  ], {
    cwd: root,
    env: {
      ...process.env,
      PERSONAFORGE_SKIP_PLAYWRIGHT_WEB_SERVER: "1",
      TMP: resolve(root, ".tmp"),
      TEMP: resolve(root, ".tmp")
    },
    stdio: "inherit",
    windowsHide: true
  });
  const [code] = await once(child, "exit");
  return code ?? 1;
}

async function stop(child) {
  if (child.exitCode !== null) {
    return;
  }
  child.kill();
  await Promise.race([once(child, "exit"), new Promise((resolveWait) => setTimeout(resolveWait, 2_000))]);
}

process.on("exit", () => {
  for (const child of processes) {
    if (child.exitCode === null) {
      child.kill();
    }
  }
});

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
