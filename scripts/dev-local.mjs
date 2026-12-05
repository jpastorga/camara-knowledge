import { spawn, spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { existsSync } from "node:fs";
import { createServer } from "node:net";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import nextEnv from "@next/env";

const root = fileURLToPath(new URL("../", import.meta.url));
const inheritedOpenAIKey = process.env.OPENAI_API_KEY;
delete process.env.OPENAI_API_KEY;
nextEnv.loadEnvConfig(root, true);
if (!process.env.OPENAI_API_KEY && inheritedOpenAIKey)
  process.env.OPENAI_API_KEY = inheritedOpenAIKey;
const python =
  process.env.RAGAS_PYTHON ??
  join(
    root,
    ".venv",
    process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
  );
const pythonPort = Number(process.env.RAGAS_PORT ?? 8000);
const webPort = Number(process.env.PORT ?? 3000);
const crossEncoderEnabled = process.env.CROSS_ENCODER_ENABLED === "true";
const crossEncoderPort = Number(process.env.CROSS_ENCODER_PORT ?? 8001);
const crossEncoderPython =
  process.env.CROSS_ENCODER_PYTHON ??
  join(
    root,
    ".venv-cross-encoder",
    process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
  );
const env = {
  ...process.env,
  RAGAS_SERVICE_URL: `http://127.0.0.1:${pythonPort}`,
  RAGAS_SERVICE_TOKEN:
    process.env.RAGAS_SERVICE_TOKEN || randomBytes(32).toString("hex"),
  RAGAS_DO_NOT_TRACK: "true",
  ...(crossEncoderEnabled
    ? {
        CROSS_ENCODER_SERVICE_URL: `http://127.0.0.1:${crossEncoderPort}`,
        CROSS_ENCODER_SERVICE_TOKEN:
          process.env.CROSS_ENCODER_SERVICE_TOKEN ||
          randomBytes(32).toString("hex"),
      }
    : {}),
};

function fail(message) {
  console.error(message);
  process.exit(1);
}
if (!existsSync(python))
  fail(
    "Falta .venv. Crealo con python3 -m venv .venv y ejecutá .venv/bin/python -m pip install --require-hashes -r requirements-lock.txt.",
  );
const dependencies = spawnSync(
  python,
  [
    "-c",
    "import importlib.util, fastapi, uvicorn, ragas; assert importlib.util.find_spec('deepeval')",
  ],
  { cwd: root, env, encoding: "utf8" },
);
if (dependencies.status !== 0)
  fail(
    "Faltan dependencias de RAGAS / DeepEval o no son compatibles. Ejecutá .venv/bin/python -m pip install --require-hashes -r requirements-lock.txt.",
  );
if (crossEncoderEnabled) {
  const hint =
    "Falta el entorno de Cross-Encoder. Creá .venv-cross-encoder e instalá requirements-cross-encoder.txt, o configurá CROSS_ENCODER_PYTHON.";
  if (!existsSync(crossEncoderPython)) fail(hint);
  const probe = spawnSync(
    crossEncoderPython,
    ["-c", "import fastapi, uvicorn, sentence_transformers"],
    { cwd: root, env, encoding: "utf8" },
  );
  if (probe.status !== 0) fail(hint);
}
const ports = [
  pythonPort,
  webPort,
  ...(crossEncoderEnabled ? [crossEncoderPort] : []),
];
if (new Set(ports).size !== ports.length)
  fail("Los puertos web, RAGAS y Cross-Encoder deben ser distintos.");
for (const port of ports) {
  if (!Number.isInteger(port) || port < 1 || port > 65535)
    fail("Los puertos deben estar entre 1 y 65535.");
  try {
    await new Promise((resolve, reject) => {
      const probe = createServer();
      probe.once("error", reject);
      probe.listen(port, "127.0.0.1", () => probe.close(resolve));
    });
  } catch {
    fail(
      `El puerto ${port} ya está ocupado. Detené el servicio anterior o configurá PORT y RAGAS_PORT.`,
    );
  }
}
if (webPort === pythonPort) fail("PORT y RAGAS_PORT deben ser distintos.");
if (!env.OPENAI_API_KEY)
  console.warn(
    "Falta OPENAI_API_KEY: configurala en .env.local para embeddings y RAGAS. El resto de la aplicación puede iniciarse.",
  );

const children = [];
let stopping = false;
function signalChild(child, signal) {
  if (!child.pid) return;
  try {
    if (process.platform === "win32") child.kill(signal);
    else process.kill(-child.pid, signal);
  } catch (error) {
    if (error.code !== "ESRCH")
      console.error("No se pudo detener un proceso local.");
  }
}
function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  process.exitCode = code;
  for (const child of children) signalChild(child, "SIGTERM");
  setTimeout(() => {
    for (const child of children) signalChild(child, "SIGKILL");
  }, 5000).unref();
}
function start(command, args) {
  const child = spawn(command, args, {
    cwd: root,
    env,
    stdio: "inherit",
    detached: process.platform !== "win32",
  });
  children.push(child);
  child.on("error", () => {
    console.error("No se pudo iniciar un servicio local.");
    stop(1);
  });
  child.on("exit", (code) => {
    if (!stopping) stop(code ?? 1);
  });
  return child;
}
process.on("SIGINT", () => stop());
process.on("SIGTERM", () => stop());
start(python, [
  "-m",
  "uvicorn",
  "scripts.ragas_service:app",
  "--host",
  "127.0.0.1",
  "--port",
  String(pythonPort),
  "--no-access-log",
]);
if (crossEncoderEnabled)
  start(crossEncoderPython, [
    "-m",
    "uvicorn",
    "scripts.cross_encoder_service:app",
    "--host",
    "127.0.0.1",
    "--port",
    String(crossEncoderPort),
    "--no-access-log",
  ]);
try {
  let ready = false;
  for (let attempt = 0; attempt < 40 && !stopping; attempt++) {
    try {
      const response = await fetch(`${env.RAGAS_SERVICE_URL}/health`, {
        headers: { Authorization: `Bearer ${env.RAGAS_SERVICE_TOKEN}` },
        signal: AbortSignal.timeout(1000),
      });
      if (response.ok) {
        ready = true;
        break;
      }
    } catch {
      /* Wait for the local listener. */
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  if (!ready) throw new Error("RAGAS startup failed");
  if (crossEncoderEnabled) {
    let crossReady = false;
    for (let attempt = 0; attempt < 40 && !stopping; attempt++) {
      try {
        const response = await fetch(
          `${env.CROSS_ENCODER_SERVICE_URL}/health`,
          {
            headers: {
              Authorization: `Bearer ${env.CROSS_ENCODER_SERVICE_TOKEN}`,
            },
            signal: AbortSignal.timeout(1000),
          },
        );
        if (response.ok && (await response.json()).configured) {
          crossReady = true;
          break;
        }
      } catch {
        /* Wait for the optional listener. */
      }
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    if (!crossReady) throw new Error("Cross-Encoder startup failed");
  }
  if (!stopping) {
    start(process.execPath, [
      join(root, "node_modules/next/dist/bin/next"),
      "dev",
      "--hostname",
      "127.0.0.1",
      "--port",
      String(webPort),
    ]);
    console.log(
      `Laboratorio: http://127.0.0.1:${webPort} · RAGAS / DeepEval: ${env.RAGAS_SERVICE_URL} · Supabase remoto`,
    );
  }
} catch {
  console.error(
    "No se pudieron iniciar los servicios locales. Revisá RAGAS y, si está habilitado, Cross-Encoder.",
  );
  stop(1);
}
