import type { Metadata } from "next";
import Link from "next/link";
import { papers } from "./papers";

export const metadata: Metadata = {
  title: "Research Library — Orqen",
  description: "Twelve papers on agent execution, tool use, memory, and evaluation, with notes connecting each paper to Orqen.",
};

export default function Research() {
  return (
    <main>
      <div className="wrap research-mast">
        <p className="eyebrow">ORQEN / READING ROOM</p>
        <h1>Research library.</h1>
        <p>What makes an agent useful, controllable, and testable? These papers cover the execution loops, tools, memory, and evaluation methods behind that question.</p>
      </div>
      <section className="wrap research-section" aria-labelledby="research-heading">
        <div className="research-header">
          <h2 id="research-heading">Selected papers</h2>
          <span className="mono">{papers.length} PAPERS · ARXIV</span>
        </div>
        <div className="research-grid">
          {papers.map((paper) => (
            <article className="paper" key={paper.id}>
              <p className="eyebrow">{paper.category} / {paper.year}</p>
              <h3>{paper.title}</h3>
              <p className="paper-author">{paper.authors} · arXiv:{paper.id}</p>
              <p>{paper.summary}</p>
              <p className="paper-context">{paper.connection}</p>
              <div className="paper-links">
                <a aria-label={`Read ${paper.title} on arXiv`} href={`https://arxiv.org/abs/${paper.id}`}>arXiv</a>
                <Link href={paper.href}>{paper.link}</Link>
              </div>
            </article>
          ))}
        </div>
      </section>
    </main>
  );
}
