import { useState } from "react";
import { Loader2, X } from "lucide-react";
import { api } from "../lib/api";
import type { AuthUser } from "../lib/types";
import { cn } from "../lib/utils";

interface AuthModalProps {
  open: boolean;
  onClose: () => void;
  onAuthenticated: (user: AuthUser) => Promise<void>;
}

export function AuthModal({ open, onClose, onAuthenticated }: AuthModalProps) {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res =
        mode === "signup"
          ? await api.signup({ name: name.trim(), email: email.trim(), password })
          : await api.login({ email: email.trim(), password });
      await onAuthenticated(res.user);
      setName("");
      setEmail("");
      setPassword("");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-black/65 backdrop-blur-[2px]" onClick={onClose} />
      <div className="relative z-10 w-full max-w-sm rounded-2xl bg-[var(--drawer)] border border-[var(--border-strong)] overflow-hidden shadow-2xl">
        <div className="px-6 pt-5 pb-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <svg width="22" height="22" viewBox="0 0 28 28" fill="none" aria-hidden="true">
              <path d="M14 3L19 5.8V11.4L14 14.2L9 11.4V5.8L14 3Z" fill="var(--ink)" />
              <path d="M8.2 13.4L13.2 16.2V21.8L8.2 24.6L3.2 21.8V16.2L8.2 13.4Z" fill="var(--ink)" opacity="0.92" />
              <path d="M19.8 13.4L24.8 16.2V21.8L19.8 24.6L14.8 21.8V16.2L19.8 13.4Z" fill="var(--ink)" opacity="0.78" />
            </svg>
            <span className="text-[15px] font-semibold text-[var(--ink)]">
              {mode === "login" ? "Sign in to Aura" : "Create account"}
            </span>
          </div>
          <button
            onClick={onClose}
            aria-label="Close"
            className="h-7 w-7 rounded-md flex items-center justify-center text-[var(--ink-muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-hover)] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="px-6 mb-4">
          <div className="grid grid-cols-2 p-1 rounded-xl bg-[var(--surface-recessed)] border border-[var(--border)]">
            {(["login", "signup"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => {
                  setMode(m);
                  setError(null);
                }}
                className={cn(
                  "h-7.5 rounded-lg text-[12.5px] font-medium transition cursor-pointer",
                  mode === m
                    ? "bg-[var(--surface-active)] text-[var(--ink)] border border-[var(--border-strong)]"
                    : "text-[var(--ink-muted)] hover:text-[var(--ink-secondary)] border border-transparent"
                )}
              >
                {m === "login" ? "Sign in" : "Sign up"}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleSubmit} className="px-6 pb-6 space-y-3">
          {mode === "signup" && (
            <div>
              <label className="block text-[12px] text-[var(--ink-secondary)] mb-1">Full name</label>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                placeholder="Jane Doe"
                className="w-full h-9 rounded-lg bg-[var(--surface-recessed)] border border-[var(--border)] px-3 text-[13px] text-[var(--ink)] outline-none focus:border-[var(--border-strong)]"
              />
            </div>
          )}

          <div>
            <label className="block text-[12px] text-[var(--ink-secondary)] mb-1">Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              placeholder="you@example.com"
              className="w-full h-9 rounded-lg bg-[var(--surface-recessed)] border border-[var(--border)] px-3 text-[13px] text-[var(--ink)] outline-none focus:border-[var(--border-strong)]"
            />
          </div>

          <div>
            <label className="block text-[12px] text-[var(--ink-secondary)] mb-1">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={mode === "signup" ? 6 : 1}
              placeholder={mode === "signup" ? "At least 6 characters" : "••••••••"}
              className="w-full h-9 rounded-lg bg-[var(--surface-recessed)] border border-[var(--border)] px-3 text-[13px] text-[var(--ink)] outline-none focus:border-[var(--border-strong)]"
            />
          </div>

          {error && (
            <div className="px-3 py-2 rounded-lg text-[12px] bg-[var(--danger-soft)] border border-[var(--danger)]/30 text-[var(--danger)]">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full h-9.5 mt-1 rounded-lg text-[13px] font-medium bg-[var(--ink)] text-[var(--bg)] hover:opacity-90 transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
          >
            {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            {mode === "login" ? "Sign in" : "Create account"}
          </button>

          <button
            type="button"
            onClick={onClose}
            className="w-full h-8 text-[12px] text-[var(--ink-muted)] hover:text-[var(--ink)] transition cursor-pointer"
          >
            Continue as Guest (no account needed)
          </button>
        </form>
      </div>
    </div>
  );
}
