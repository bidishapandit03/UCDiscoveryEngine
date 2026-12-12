import { readFile } from "node:fs/promises";
import path from "node:path";
import type {
  OpportunitiesData,
  PipelineData,
  QuestionsData,
  SummaryData,
  ThemeEvidence,
  ThemesData,
  ValidationData,
} from "./types";

const DATA_DIR = path.join(process.cwd(), "public", "data");
const THEME_ID_PATTERN = /^[a-z_]+-\d+$/;

async function readJsonFile<T>(relativePath: string): Promise<T | null> {
  try {
    const raw = await readFile(path.join(DATA_DIR, relativePath), "utf8");
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

export async function loadSummary(): Promise<SummaryData | null> {
  return readJsonFile<SummaryData>("summary.json");
}

export async function loadPipeline(): Promise<PipelineData | null> {
  return readJsonFile<PipelineData>("pipeline.json");
}

export async function loadThemes(): Promise<ThemesData | null> {
  return readJsonFile<ThemesData>("themes.json");
}

export async function loadOpportunities(): Promise<OpportunitiesData | null> {
  return readJsonFile<OpportunitiesData>("opportunities.json");
}

export async function loadQuestions(): Promise<QuestionsData | null> {
  return readJsonFile<QuestionsData>("questions.json");
}

export async function loadValidation(): Promise<ValidationData | null> {
  return readJsonFile<ValidationData>("validation.json");
}

export async function loadThemeEvidence(id: string): Promise<ThemeEvidence | null> {
  if (!THEME_ID_PATTERN.test(id)) {
    return null;
  }
  return readJsonFile<ThemeEvidence>(path.join("evidence", `${id}.json`));
}

export async function loadThemeIds(): Promise<string[]> {
  const themes = await loadThemes();
  return themes?.themes.map((theme) => theme.id) ?? [];
}
