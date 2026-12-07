import Link from "next/link";

export const github = "https://github.com/lakerss6/orqen";

export function Icon({ name }: { name: string }) {
  const paths: Record<string, string> = {
    mark: "M12 2 21 7v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10 M7.5 4.5l9 5",
    terminal: "m5 6 5 6-5 6 M12 18h7",
    tools: "m8 5-6 7 6 7 M16 5l6 7-6 7 M14 3l-4 18",
    pulse: "M2 12h5l3-6 4 12 3-6h5",
    memory: "M4 5c0-2 16-2 16 0v14c0 2-16 2-16 0z M4 5c0 2 16 2 16 0 M4 12c0 2 16 2 16 0",
  };
  return <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.45" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>;
}

function Brand() {
  return <Link href="/" className="brand"><Icon name="mark" />Orqen</Link>;
}

export function SiteHeader() {
  return (
    <header className="site-header">
      <div className="wrap flex items-center justify-between">
        <Brand />
        <nav aria-label="Main navigation" className="flex items-center">
          <a href="/#start-here">Start here</a>
          <a href="/#docs">Docs</a>
          <a href="/#playground">Live demo</a>
          <Link href="/research/">Research</Link>
          <a className="nav-github" href={github}>GitHub</a>
        </nav>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="wrap flex flex-wrap items-center justify-between">
        <Brand />
        <p>The execution layer for autonomous intelligence.</p>
        <div className="footer-links"><Link href="/research/">Research</Link><a href={`${github}/blob/main/LICENSE`}>MIT License</a></div>
      </div>
    </footer>
  );
}
