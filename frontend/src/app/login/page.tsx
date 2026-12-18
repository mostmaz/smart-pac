"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Stethoscope } from "lucide-react";
import { api, ApiError, setSession } from "@/lib/api";
import { Button, Card, Input } from "@/components/ui";

export default function Login() {
  const router = useRouter();
  const [u, setU] = useState("");
  const [p, setP] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const r = await api<{ access_token: string; user: unknown }>("/api/auth/login", { method: "POST", body: new URLSearchParams({ username: u, password: p }) });
      setSession(r.access_token, r.user);
      router.replace("/");
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Cannot reach server");
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="flex min-h-screen items-center justify-center bg-[#0F172A] p-4">
      <Card className="w-full max-w-sm p-6">
        <div className="mb-5 flex items-center gap-2"><Stethoscope className="h-7 w-7 text-teal-700" /><h1 className="text-xl font-semibold">Smart PAC</h1></div>
        <form onSubmit={submit} className="space-y-3">
          <label className="block text-sm">Username<Input autoComplete="username" value={u} onChange={(e) => setU(e.target.value)} required /></label>
          <label className="block text-sm">Password<Input type="password" autoComplete="current-password" value={p} onChange={(e) => setP(e.target.value)} required /></label>
          {err && <p role="alert" className="text-sm text-red-700">{err}</p>}
          <Button className="w-full" disabled={busy}>Sign in</Button>
        </form>
        <p className="mt-4 text-xs text-slate-500">Prototype for development with synthetic patients only. Decision support, not clinical clearance.</p>
      </Card>
    </div>
  );
}
