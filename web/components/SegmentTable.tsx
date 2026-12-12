import type { SegmentTable as SegmentTableType } from "@/lib/types";
import { formatNumber } from "@/lib/format";
import { EvidenceBadge } from "./EvidenceBadge";

export function SegmentTable({ table, limit = 10 }: { table: SegmentTableType; limit?: number }) {
  const rows = table.rows.slice(0, limit);

  return (
    <section className="segment-block">
      <h4>{table.title}</h4>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Segment</th>
              <th scope="col" className="numeric">
                Count
              </th>
              <th scope="col" className="numeric">
                Share
              </th>
              <th scope="col">Evidence</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.segment}>
                <td>{row.segment.replaceAll("_", " ")}</td>
                <td className="numeric">{formatNumber(row.n)}</td>
                <td className="numeric">{row.share_of_n_total_pct.toFixed(1)}%</td>
                <td>
                  <EvidenceBadge strength={row.evidence_strength} />
                  <span className="tiny-note">{row.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {table.rows.length > limit ? (
        <p className="table-note">
          Showing the top {limit} of {table.rows.length} segments.
        </p>
      ) : null}
    </section>
  );
}
