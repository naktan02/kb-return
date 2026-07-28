"use client";

import { ArrowLeft, ArrowRight, LockKeyhole, ShieldCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { KBBrand, StarCoach } from "@/components/brand";
import { login } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [loginId, setLoginId] = useState("kbreturn@kbfg.local");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await login(loginId, password);
      router.push("/workspace/return");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "로그인하지 못했습니다.");
      setLoading(false);
    }
  }

  return (
    <main className="loginPage">
      <header>
        <button type="button" onClick={() => router.push("/")} aria-label="돌아가기">
          <ArrowLeft />
        </button>
        <KBBrand />
        <span />
      </header>
      <section>
        <div className="loginCharacter">
          <StarCoach pose={0} />
        </div>
        <span className="loginEyebrow">KB Re:Turn Secure Access</span>
        <h1>다시 오셨군요.</h1>
        <p>사내 데모 계정으로 안전하게 로그인하세요.</p>
        <form onSubmit={submit}>
          <label>
            <span>아이디</span>
            <input
              type="email"
              value={loginId}
              onChange={(event) => setLoginId(event.target.value)}
              autoComplete="username"
              required
            />
          </label>
          <label>
            <span>비밀번호</span>
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              minLength={8}
              required
              placeholder="배포 환경에서 제공된 데모 비밀번호"
            />
          </label>
          {error && <p className="inlineError">{error}</p>}
          <button className="loginButton" type="submit" disabled={loading}>
            {loading ? "인증 중…" : "로그인"}
            <ArrowRight size={18} />
          </button>
        </form>
        <div className="loginTrust">
          <ShieldCheck size={18} />
          <div>
            <strong>데모 전용 인증</strong>
            <span>실제 고객정보나 카드번호를 수집하지 않습니다.</span>
          </div>
        </div>
        <div className="ssoNotice">
          <LockKeyhole size={15} />
          실제 사내 운영 전환 시 KB 통합 SSO/OIDC로 교체됩니다.
        </div>
      </section>
    </main>
  );
}

