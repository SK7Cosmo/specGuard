import Head from "next/head";

const repository = "https://github.com/SK7Cosmo/SpecGuard";
const release = `${repository}/releases/tag/v0.1.0`;
const download = `${repository}/releases/download/v0.1.0/SpecGuard-0.1.0-windows-x64.zip`;

const capabilities = [
  ["Pin the specification and source", "Stage Markdown or YAML requirements against an exact Git revision, preserving a reproducible audit baseline."],
  ["Trace requirements to implementation", "Inspect source spans, candidate coverage gaps and reviewed boundary cases. Optional AI trace suggestions require human review."],
  ["Review test evidence", "Import JUnit XML or run the approved Loan API suite locally. Inspect evidence origin and review the assertions behind each verdict."],
  ["Keep conclusions auditable", "Distinguish verified, failed and unresolved criteria, reopen historical baselines and export the audit record."],
];

const screenshots = [
  ["01-audit-workspace.png", "Audit overview", "Traceable, criterion-level audit results."],
  ["04-indexed-source-spans.png", "Source traceability", "Pinned source excerpts and indexed line ranges."],
  ["08-native-execution-results.png", "Native test evidence", "Recorded results from the approved Loan API suite."],
  ["11-reviewed-assertion.png", "Assertion review", "A human-reviewed assertion linked to its criterion."],
];

export default function Showcase() {
  return <div className="showcase">
    <Head>
      <title>SpecGuard · Evidence-driven specification verification</title>
      <meta name="description" content="Connect software requirements, pinned source and reviewed test evidence in a reproducible audit. Watch the showcase and download SpecGuard for Windows." />
    </Head>
    <a className="skip" href="#showcase-content">Skip to content</a>
    <header className="showcase-header">
      <a className="showcase-brand" href="/"><span className="brand-mark" aria-hidden="true">SG</span>SpecGuard</a>
      <nav aria-label="Showcase navigation">
        <a href="#capabilities">Capabilities</a>
        <a href="/development-analytics.html">Codex analytics</a>
        <a href={repository}>GitHub</a>
      </nav>
    </header>
    <main id="showcase-content">
      <section className="showcase-hero" aria-labelledby="showcase-title">
        <div className="showcase-intro">
          <p className="showcase-kicker">SPECIFICATION VERIFICATION</p>
          <h1 id="showcase-title">Make software correctness reviewable.</h1>
          <p className="showcase-lead">SpecGuard connects requirements, pinned source, test evidence and human review so every audit conclusion has a traceable basis.</p>
          <div className="showcase-actions">
            <a className="showcase-primary" href={download}>Download for Windows <span aria-hidden="true">↓</span></a>
            <a className="showcase-secondary" href={repository}>View source on GitHub <span aria-hidden="true">↗</span></a>
          </div>
          <p className="showcase-release">v0.1.0 · Windows x64 ZIP · <a href={release}>Release notes &amp; checksum</a></p>
        </div>
        <figure className="showcase-video">
          <video controls playsInline preload="metadata" poster="/showcase/poster.png" aria-label="Narrated SpecGuard product showcase">
            <source src="/showcase/showcase.mp4" type="video/mp4" />
            <track kind="captions" src="/showcase/narration.vtt" srcLang="en" label="English" />
            <p><a href="/showcase/showcase.mp4">Open the narrated MP4</a></p>
          </video>
          <figcaption><strong>Product walkthrough</strong><a href="/showcase/showcase.mp4">Open video <span aria-hidden="true">↗</span></a></figcaption>
        </figure>
      </section>
      <section className="showcase-section" id="capabilities" aria-labelledby="capabilities-title">
        <h2 id="capabilities-title">From specification to evidence</h2>
        <div className="showcase-capabilities">
          {capabilities.map(([title, description]) => <article key={title}>
            <h3>{title}</h3><p>{description}</p>
          </article>)}
        </div>
      </section>
      <section className="showcase-section" aria-labelledby="screenshots-title">
        <h2 id="screenshots-title">Inside SpecGuard</h2>
        <p className="showcase-section-lead">Original captures from the Local Engineering Loan API audit. Select an image to view it at full resolution.</p>
        <div className="showcase-gallery">
          {screenshots.map(([file, title, detail]) => <figure key={file}>
            <a href={`/showcase/${file}`} aria-label={`View full-size screenshot of ${title}`}>
              <img src={`/showcase/${file}`} width="1920" height="1080" alt={`${title} in the SpecGuard audit workspace`} loading="lazy" />
            </a>
            <figcaption><strong>{title}</strong><span>{detail}</span></figcaption>
          </figure>)}
        </div>
      </section>
      <section className="showcase-section showcase-explore" aria-labelledby="explore-title">
        <h2 id="explore-title">Explore the project</h2>
        <div className="showcase-explore-grid">
          <article>
            <h3>Codex development analytics</h3>
            <p>Explore recorded development executions, lifecycle phases, models, effort and outcomes through the interactive dashboard.</p>
            <a href="/development-analytics.html">Open interactive analytics <span aria-hidden="true">→</span></a>
          </article>
          <article>
            <h3>Hosted Demo</h3>
            <p>Walk through a saved synthetic audit with recorded evidence and illustrative GitHub Insights directly in your browser.</p>
            <a href="/hosted-demo.html">Explore the saved audit <span aria-hidden="true">→</span></a>
          </article>
        </div>
      </section>
      <section className="showcase-section showcase-scope" aria-labelledby="scope-title">
        <h2 id="scope-title">Research-grade scope</h2>
        <p>SpecGuard is a research-grade workbench for specification verification. The Windows release supports approved public and synthetic examples in Local Engineering. Hosted Demo serves recorded evidence only. Live repository intake, test execution and AI dispatch are subject to local authorization and capability-specific restrictions. Verdicts depend on reviewed evidence and do not establish universal software correctness or enterprise security certification.</p>
      </section>
    </main>
    <footer className="showcase-footer"><span>SpecGuard · v0.1.0</span><a href={repository}>Source &amp; engineering evidence</a></footer>
  </div>;
}
