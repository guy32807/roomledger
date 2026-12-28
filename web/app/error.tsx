"use client"; // error boundaries must be Client Components

export default function ErrorPage() {
  return (
    <section className="card stack tight" role="alert">
      <h2>This page could not load</h2>
      <p className="muted">Check that the Python API is running on port 8500, then reload.</p>
      <div>
        <button onClick={() => window.location.reload()}>Reload</button>
      </div>
    </section>
  );
}
