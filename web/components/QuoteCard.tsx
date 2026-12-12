import { sourceLabel } from "@/lib/format";
import type { Quote } from "@/lib/types";

export function QuoteCard({ quote }: { quote: Quote }) {
  return (
    <blockquote className="quote-card">
      <p>“{quote.text}”</p>
      <footer>
        <span>{sourceLabel(quote.source_type)}</span>
        <code>{quote.id}</code>
      </footer>
    </blockquote>
  );
}
