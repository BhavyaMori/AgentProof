/**
 * AgentProof root application shell placeholder.
 * Full navigation shell and 7 pages will be implemented in Phase 3.
 */
function App(): JSX.Element {
  return (
    <main className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-lg rounded-[12px] border border-[var(--ap-border-primary)] bg-[var(--ap-bg-surface)] p-6">
        <div className="flex items-center justify-between gap-4">
          <h1 className="text-xl font-semibold tracking-tight text-[var(--ap-text-primary)]">
            AgentProof
          </h1>
          <span className="rounded-full bg-[var(--ap-status-success)]/15 px-3 py-1 text-xs font-medium text-[var(--ap-status-success)]">
            Phase 1 Ready
          </span>
        </div>
        <p className="mt-2 text-sm text-[var(--ap-text-secondary)]">
          AI Reliability, Evaluation &amp; Red-Teaming Platform — repository
          scaffolding initialized.
        </p>
      </div>
    </main>
  );
}

export default App;
