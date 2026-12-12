import Link from "next/link";

export function Header() {
  return (
    <header className="site-header">
      <div className="container header-inner">
        <div>
          <p className="eyebrow">Independent public-data research</p>
          <Link className="site-title" href="/">
            Repeat-booking discovery engine
          </Link>
        </div>
        <p className="header-note">Home services · India · 90-day repeat booking</p>
      </div>
    </header>
  );
}
