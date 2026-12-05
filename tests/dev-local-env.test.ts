import {
  mkdtempSync,
  mkdirSync,
  readFileSync,
  writeFileSync,
  symlinkSync,
  rmSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { spawnSync } from "node:child_process";
import { expect, it } from "vitest";

it.each([
  ["OPENAI_API_KEY=file-fixture-key\n", "file-fixture-key"],
  ["OPENAI_API_KEY=\n", "inherited-fixture-key"],
  [null, "inherited-fixture-key"],
])(
  "loads the local evaluator credential before starting child processes (%s)",
  (contents, expected) => {
    const root = mkdtempSync(join(tmpdir(), "camara-local-env-"));
    try {
      mkdirSync(join(root, "scripts"));
      writeFileSync(
        join(root, "scripts/dev-local.mjs"),
        readFileSync(resolve("scripts/dev-local.mjs")),
      );
      symlinkSync(resolve("node_modules"), join(root, "node_modules"), "dir");
      if (contents !== null) writeFileSync(join(root, ".env.local"), contents);
      const python = join(root, "python-probe.mjs");
      writeFileSync(
        python,
        `#!/usr/bin/env node
import { writeFileSync } from "node:fs";
writeFileSync("credential-probe.json", JSON.stringify({ key: process.env.OPENAI_API_KEY }));
process.exit(1);
`,
        { mode: 0o700 },
      );
      const result = spawnSync(
        process.execPath,
        [join(root, "scripts/dev-local.mjs")],
        {
          cwd: root,
          env: {
            PATH: process.env.PATH,
            NODE_ENV: "development",
            OPENAI_API_KEY: "inherited-fixture-key",
            RAGAS_PYTHON: python,
          },
          encoding: "utf8",
          timeout: 10000,
        },
      );
      expect(result.error).toBeUndefined();
      expect(result.status).toBe(1);
      expect(result.stderr).toContain("Faltan dependencias");
      expect(
        JSON.parse(readFileSync(join(root, "credential-probe.json"), "utf8"))
          .key,
      ).toBe(expected);
    } finally {
      rmSync(root, { recursive: true, force: true });
    }
  },
);

it("reports missing optional Cross-Encoder runtime before starting any services", () => {
  const root = mkdtempSync(join(tmpdir(), "camara-ce-launch-"));
  try {
    mkdirSync(join(root, "scripts"));
    writeFileSync(
      join(root, "scripts/dev-local.mjs"),
      readFileSync(resolve("scripts/dev-local.mjs")),
    );
    symlinkSync(resolve("node_modules"), join(root, "node_modules"), "dir");
    const python = join(root, "python-ok.mjs");
    writeFileSync(python, "#!/usr/bin/env node\nprocess.exit(0);\n", {
      mode: 0o700,
    });
    const result = spawnSync(
      process.execPath,
      [join(root, "scripts/dev-local.mjs")],
      {
        cwd: root,
        env: {
          PATH: process.env.PATH,
          NODE_ENV: "development",
          RAGAS_PYTHON: python,
          CROSS_ENCODER_ENABLED: "true",
          CROSS_ENCODER_PYTHON: join(root, "missing-python"),
        },
        encoding: "utf8",
        timeout: 10000,
      },
    );
    expect(result.status).toBe(1);
    expect(result.stderr).toContain("Cross-Encoder");
    expect(result.stderr).toContain("requirements-cross-encoder.txt");
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});
