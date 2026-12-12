import { readFile, stat } from "node:fs/promises";
import path from "node:path";

const dataDir = path.join(process.cwd(), "public", "data");
const required = [
  "summary.json",
  "pipeline.json",
  "themes.json",
  "opportunities.json",
  "questions.json",
  "validation.json",
];

const failures = [];

async function readJson(relativePath) {
  const fullPath = path.join(dataDir, relativePath);
  try {
    await stat(fullPath);
  } catch {
    failures.push(`Missing ${relativePath}`);
    return null;
  }
  try {
    return JSON.parse(await readFile(fullPath, "utf8"));
  } catch (error) {
    failures.push(`Invalid JSON in ${relativePath}: ${error.message}`);
    return null;
  }
}

function findNulls(value, trail = "") {
  if (value === null) {
    failures.push(`Null summary value at ${trail || "summary"}`);
    return;
  }
  if (Array.isArray(value)) {
    value.forEach((item, index) => findNulls(item, `${trail}[${index}]`));
    return;
  }
  if (typeof value === "object" && value !== null) {
    for (const [key, child] of Object.entries(value)) {
      findNulls(child, trail ? `${trail}.${key}` : key);
    }
  }
}

const payloads = {};
for (const file of required) {
  payloads[file] = await readJson(file);
}

if (payloads["summary.json"]) {
  findNulls(payloads["summary.json"], "summary");
}

if (payloads["themes.json"]) {
  const themes = payloads["themes.json"];
  if (!Array.isArray(themes.themes) || !themes.themes.length) {
    failures.push("themes.json has no themes");
  } else {
    if (themes.total !== themes.themes.length) {
      failures.push("themes.json total does not match themes length");
    }
    for (const theme of themes.themes) {
      if (!theme.id || !theme.evidenceFile) {
        failures.push("themes.json contains a theme without an id or evidenceFile");
        continue;
      }
      await readJson(theme.evidenceFile);
    }
  }
}

if (failures.length) {
  console.error("Data check failed:");
  for (const failure of failures) {
    console.error(`- ${failure}`);
  }
  process.exit(1);
}

console.log(
  `Data check passed: ${required.length} root files, ${payloads["themes.json"].themes.length} theme evidence files.`,
);
