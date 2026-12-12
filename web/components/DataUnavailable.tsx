export function DataUnavailable({ file }: { file: string }) {
  return (
    <section className="data-unavailable" role="alert" aria-labelledby="data-unavailable-title">
      <p className="eyebrow">Data problem</p>
      <h2 id="data-unavailable-title">data unavailable</h2>
      <p>
        This page could not read <code>{file}</code>. The app has not substituted
        placeholder numbers.
      </p>
      <p className="muted">
        Run the data exporter, confirm the file exists under{" "}
        <code>web/public/data</code>, then rebuild.
      </p>
    </section>
  );
}
