import type { Metadata } from "next";
import { LoginForm } from "@/components/login-form";

export const metadata: Metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <section className="card stack narrow">
      <div>
        <h1>Sign in</h1>
        <p className="muted small">
          Try ana@maple.test (manager), ben@maple.test, or dina@harbor.test at another company. The password is
          practice-only.
        </p>
      </div>
      <LoginForm />
    </section>
  );
}
