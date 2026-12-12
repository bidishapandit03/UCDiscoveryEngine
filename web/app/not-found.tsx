import Link from "next/link";

export default function NotFound() {
  return (
    <section className="data-unavailable">
      <p className="eyebrow">Not found</p>
      <h1>Page not found</h1>
      <p>The page or theme evidence file you requested does not exist.</p>
      <p>
        <Link className="text-link" href="/themes#themes">
          Back to themes
        </Link>
      </p>
    </section>
  );
}
