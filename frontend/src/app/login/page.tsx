"use client";

/**
 * 네 가지 합성 고객 중 하나를 고르고 버튼 한 번으로 세션을 만드는 진입 화면이다.
 * 아이디·비밀번호를 받지 않으며, 전환 애니메이션 중 중복 클릭을 막은 뒤
 * 서버가 발급한 토큰과 사용자 정보만 브라우저 저장소에 보관한다.
 */
import { ArrowLeft, ArrowRight, ShieldCheck, Sparkles } from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  KBBrand,
  StarFriend,
  type StarFriendName,
} from "@/components/brand";
import { startDemo } from "@/lib/api";
import type { ScenarioCode } from "@/lib/types";

const scenarios: Array<{
  code: ScenarioCode;
  friend: StarFriendName;
  title: string;
  introduction: string;
}> = [
  {
    code: "young_professional",
    friend: "kiki",
    title: "국민 · 20대 여성",
    introduction: "출퇴근길 카페와 간편결제, 주말 문화생활을 즐겨요.",
  },
  {
    code: "family_manager",
    friend: "bibi",
    title: "준호 · 40대 남성",
    introduction: "가족을 위해 마트·교육·주유비를 꼼꼼하게 관리해요.",
  },
  {
    code: "global_nomad",
    friend: "lamu",
    title: "유진 · 30대 여성",
    introduction: "출장과 여행이 잦고 글로벌 구독 서비스를 꾸준히 이용해요.",
  },
  {
    code: "active_local",
    friend: "collie",
    title: "영수 · 50대 남성",
    introduction: "동네 상권의 병원·식당을 자주 찾고 차량 이동이 많아요.",
  },
];

export default function LoginPage() {
  const router = useRouter();
  const reduced = useReducedMotion();
  const [scenarioCode, setScenarioCode] =
    useState<ScenarioCode>("young_professional");
  const [loading, setLoading] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    // API 처리 중 중복 세션이 만들어지지 않도록 첫 클릭 이후 버튼을 잠근다.
    // 토큰 저장이 끝난 뒤에만 leaving 상태를 켜 실패 화면이 쓸려나가지 않게 한다.
    if (loading) return;
    setLoading(true);
    setError(null);
    try {
      await startDemo(scenarioCode);
      setLeaving(true);
      // 응답이 끝나면 짧은 전환만 보여주고 바로 이동한다. 데이터 준비시간 위에
      // 긴 연출을 다시 더하지 않아 로그인 완료 체감이 늦어지지 않게 한다.
      window.setTimeout(() => router.push("/workspace/return"), reduced ? 20 : 240);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "로그인하지 못했습니다.");
      setLoading(false);
    }
  }

  return (
    <motion.main
      className={`loginPage ${loading ? "isAuthenticating" : ""}`}
      animate={
        leaving && !reduced
          ? { x: "-24vw", opacity: 0, filter: "blur(12px)" }
          : { x: 0, opacity: 1, filter: "blur(0px)" }
      }
      transition={{ duration: 0.32, ease: [0.16, 1, 0.3, 1] }}
    >
      {leaving && (
        <motion.div
          className="loginTransitionSweep"
          initial={reduced ? false : { x: "-115%" }}
          animate={{ x: "115%" }}
          transition={{ duration: 0.36, ease: [0.65, 0, 0.35, 1] }}
          aria-hidden="true"
        >
          <Sparkles />
          <strong>나에게 맞는 혜택으로 이동</strong>
        </motion.div>
      )}
      <header>
        <button type="button" onClick={() => router.push("/")} aria-label="돌아가기">
          <ArrowLeft />
        </button>
        <KBBrand />
        <span />
      </header>
      <section>
        <div className="loginCharacter">
          <StarFriend
            friend={loading ? "kiki" : "bibi"}
            pose={loading ? 1 : 0}
            motion={loading ? "action" : "care"}
          />
        </div>
        <span className="loginEyebrow">KB AI Challenge 2026</span>
        <h1>{loading ? "혜택을 연결할게요." : "바로 살펴볼까요?"}</h1>
        <p>
          아이디나 비밀번호 없이 바로 시작해요. 개인정보가 없는 소비내역을
          사용합니다.
        </p>
        <div className="scenarioSelector" role="radiogroup" aria-label="소비 프로필 선택">
          {scenarios.map((scenario) => (
            <button
              type="button"
              role="radio"
              aria-checked={scenarioCode === scenario.code}
              className={scenarioCode === scenario.code ? "selected" : ""}
              key={scenario.code}
              onClick={() => setScenarioCode(scenario.code)}
              disabled={loading}
            >
              <StarFriend
                friend={scenario.friend}
                pose={scenarioCode === scenario.code ? 1 : 0}
              />
              <span>
                <strong>{scenario.title}</strong>
                <small>{scenario.introduction}</small>
              </span>
            </button>
          ))}
        </div>
        {error && <p className="inlineError">{error}</p>}
        <button
          className="loginButton loginButtonSingle"
          type="button"
          onClick={() => void submit()}
          disabled={loading}
        >
          <span>
            {loading && <Sparkles size={17} />}
            {loading ? "로그인하고 있어요" : "로그인 하기"}
          </span>
          <motion.span
            animate={loading && !reduced ? { x: [0, 7, 0] } : { x: 0 }}
            transition={{ duration: 0.72, repeat: loading ? Infinity : 0 }}
          >
            <ArrowRight size={18} />
          </motion.span>
        </button>
        <div className="loginTrust">
          <ShieldCheck size={18} />
          <div>
            <strong>개인정보 입력 없이 안전하게</strong>
            <span>카드번호·계좌번호·비밀번호를 입력받지 않습니다.</span>
          </div>
        </div>
      </section>
    </motion.main>
  );
}
