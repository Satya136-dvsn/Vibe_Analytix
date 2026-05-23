// src/app/page.tsx

export default function Home() {
  return (
    <div className="container py-20">
      <div className="flex flex-col items-center justify-center text-center max-w-3xl mx-auto space-y-8 animate-fade-up">
        <h1 className="text-5xl font-extrabold tracking-tight sm:text-6xl text-[var(--text-primary)]">
          Understand Any Codebase in <span className="text-transparent bg-clip-text bg-gradient-to-r from-[var(--color-primary-500)] to-[var(--color-accent-500)]">Seconds</span>
        </h1>
        
        <p className="text-xl text-[var(--text-secondary)]">
          AI-powered codebase analysis, architectural diagrams, and plain-english explanations for GitHub repositories, ZIP archives, and source files.
        </p>

        <div className="flex items-center gap-4 pt-4">
          <a href="/submit" className="btn btn--primary btn--lg">
            Start Analysis
          </a>
          <a href="/login" className="btn btn--secondary btn--lg">
            Sign In
          </a>
        </div>

        {/* Demo/Features section */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 pt-16 w-full text-left">
          <div className="card p-6">
            <h3 className="text-lg font-semibold mb-2">Hierarchical Summaries</h3>
            <p className="text-[var(--text-secondary)]">From high-level architecture down to line-by-line function explanations, structured for clarity.</p>
          </div>
          <div className="card p-6">
            <h3 className="text-lg font-semibold mb-2">Visual Architecture</h3>
            <p className="text-[var(--text-secondary)]">Automatically generated Mermaid diagrams for dependencies, call flows, and class relationships.</p>
          </div>
          <div className="card p-6">
            <h3 className="text-lg font-semibold mb-2">Secure & Private</h3>
            <p className="text-[var(--text-secondary)]">We run your code in sandboxed environments, never store raw source code, and respect data retention limits.</p>
          </div>
        </div>
      </div>
    </div>
  );
}
