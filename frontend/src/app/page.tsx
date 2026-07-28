"use client";

import {
  ArrowRight,
  Check,
  ChevronRight,
  Database,
  Fingerprint,
  MapPinned,
  RotateCcw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { KBBrand, StarCoach } from "@/components/brand";
import { CardVisual } from "@/components/card-visual";
import { startDemo } from "@/lib/api";

export default function LandingPage() {
  const router = useRouter();
  const reduced = useReducedMotion();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function enterDemo() {
    setLoading(true);
    setError(null);
    try {
      const session = await startDemo();
      router.push(`/workspace/replay/${session.first_replay_id}`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "데모를 시작하지 못했습니다.");
      setLoading(false);
    }
  }

  return (
    <main className="landing">
      <section className="landingHero">
        <header className="landingNav">
          <KBBrand />
          <span className="officialBadge">
            <ShieldCheck size={15} />
            KB AI Challenge 2026
          </span>
        </header>

        <motion.div
          className="heroCopy"
          initial={reduced ? false : { opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: [0.2, 0.8, 0.2, 1] }}
        >
          <p className="eyebrow">KB AI Challenge · Benefit Intelligence</p>
          <h1>
            <span>KB Re:Turn</span>
            놓친 혜택을
            <br />
            결제 순간 되돌려요.
          </h1>
          <p className="heroDescription">
            타사 카드 결제와 30종 KB국민카드 정책을 같은 기준으로 재생해,
            다음 결제까지 정확하게 안내합니다.
          </p>
          <div className="heroActions">
            <button
              className="primaryButton heroButton"
              type="button"
              onClick={enterDemo}
              disabled={loading}
            >
              {loading ? "혜택 원장 준비 중…" : "90초 데모 시작"}
              {!loading && <ArrowRight size={19} />}
            </button>
            <button
              className="textButton"
              type="button"
              onClick={() => router.push("/login")}
            >
              일반 로그인 <ChevronRight size={17} />
            </button>
          </div>
          {error && <p className="inlineError">{error}</p>}
          <p className="syntheticNotice">
            <Fingerprint size={14} />
            개인정보 없는 합성 결제내역으로 체험합니다.
          </p>
        </motion.div>

        <div className="heroVisual" aria-hidden="true">
          <motion.div
            className="returnOrbit returnOrbitOuter"
            animate={reduced ? undefined : { rotate: 360 }}
            transition={{ duration: 28, repeat: Infinity, ease: "linear" }}
          >
            <i />
            <i />
            <i />
          </motion.div>
          <div className="heroBenefit">
            <span>이번 결제에서</span>
            <strong>+2,000원</strong>
            <small>돌려받을 수 있었어요</small>
          </div>
          <StarCoach pose={1} className="heroCoach" />
          <motion.div
            className="heroCardVisual"
            initial={reduced ? false : { opacity: 0, rotate: 8, y: 32 }}
            animate={{ opacity: 1, rotate: -6, y: 0 }}
            transition={{ delay: 0.32, duration: 0.7 }}
          >
            <CardVisual
              name="노리2 체크카드"
              code="KB-NORI2-KBPAY"
              accent="#232323"
              size="large"
            />
          </motion.div>
        </div>

        <div className="heroProof">
          <span>정책 30종</span>
          <span>계산근거 100%</span>
          <span>실제 혜택 원장 비교</span>
        </div>
      </section>

      <section className="landingMoment">
        <div className="momentMeta">
          <span>18분 전 · 스타벅스 강남R점</span>
          <strong>타사 카드 20,000원</strong>
        </div>
        <div className="momentComparison">
          <div>
            <span>실제 받은 혜택</span>
            <strong>0원</strong>
          </div>
          <RotateCcw className="momentArrow" />
          <div className="momentBetter">
            <span>KB국민카드였다면</span>
            <strong>2,000원</strong>
          </div>
        </div>
        <p>
          노리2 체크카드의 커피 10% 할인 정책과 현재 실적·잔여한도를
          거래시점 기준으로 적용했습니다.
        </p>
      </section>

      <section className="landingSystem" id="how-it-works">
        <div className="sectionLead">
          <p className="eyebrow">DETERMINISTIC BY DESIGN</p>
          <h2>AI가 금액을 상상하지 않도록.</h2>
          <p>
            혜택 계산은 버전이 고정된 정책 엔진이, AI는 고객의 질문을
            이해하고 결과를 설명하는 일만 맡습니다.
          </p>
        </div>
        <div className="systemFlow">
          <article>
            <span>01</span>
            <Database />
            <h3>거래 원장 수신</h3>
            <p>승인·취소·정정을 멱등하게 기록하고 실제 수혜액을 보존합니다.</p>
          </article>
          <article>
            <span>02</span>
            <RotateCcw />
            <h3>30종 정책 재생</h3>
            <p>실적, 한도, 제외조건과 정책 기준시점을 순서대로 반영합니다.</p>
          </article>
          <article>
            <span>03</span>
            <Sparkles />
            <h3>다음 행동 안내</h3>
            <p>추가 소비 없이 보유 카드와 예정 지출 안에서 최선의 선택을 안내합니다.</p>
          </article>
        </div>
      </section>

      <section className="landingMap">
        <div className="mapIllustration" aria-hidden="true">
          <div className="mapRoad roadOne" />
          <div className="mapRoad roadTwo" />
          <span className="mapPin pinOne">KB</span>
          <span className="mapPin pinTwo">+</span>
          <span className="mapPin pinThree">₩</span>
          <div className="mapMerchantLabel">
            <small>180m · 카페</small>
            <strong>여기서는 My WE:SH</strong>
            <span>KB Pay 결제 시 약 1,200원</span>
          </div>
        </div>
        <div className="sectionLead sectionLeadLight">
          <p className="eyebrow">BENEFIT NAVIGATION</p>
          <h2>혜택을 찾아다니지 않아도, 지도가 먼저 알려줘요.</h2>
          <p>
            한국조폐공사 가맹점 기본정보와 기존 가맹점 원장을 정규화해,
            매장별로 내가 보유한 KB카드 중 가장 유리한 카드를 제시합니다.
          </p>
          <div className="mapChecks">
            <span><Check size={16} /> 공공데이터 출처 추적</span>
            <span><Check size={16} /> 잔여 할인한도 반영</span>
          </div>
        </div>
      </section>

      <section className="landingFinal">
        <MapPinned size={26} />
        <h2>이번 달, 혜택을 얼마나 잘 챙기고 있을까요?</h2>
        <p>원탭 데모에서 리플레이·한도·지도·AI 소비 코치를 모두 확인하세요.</p>
        <button
          className="primaryButton"
          type="button"
          onClick={enterDemo}
          disabled={loading}
        >
          {loading ? "준비 중…" : "KB Re:Turn 시작하기"}
          <ArrowRight size={19} />
        </button>
      </section>
    </main>
  );
}
