export function formatNumber(value: number): string {
  return new Intl.NumberFormat("en-IN").format(value);
}

export function formatPercent(value: number, digits = 1): string {
  return `${value.toFixed(digits)}%`;
}

export function titleCase(value: string): string {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

export function sourceLabel(value: string): string {
  const labels: Record<string, string> = {
    app_store: "App Store",
    play_store: "Play Store",
    reddit: "Reddit",
    youtube: "YouTube",
    earnings_call: "Earnings calls",
    shareholder_letter: "Shareholder letters",
  };
  return labels[value] ?? titleCase(value);
}
