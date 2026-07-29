"use client";

import {
  ArrowRight,
  Check,
  ChevronLeft,
  ChevronRight,
  Database,
  Fingerprint,
  MapPinned,
  Pause,
  Play,
  RotateCcw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  AnimatePresence,
  motion,
  useReducedMotion,
  useScroll,
} from "motion/react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { KBBrand, StarFriend, StarFriendsCrew } from "@/components/brand";
import { CardVisual } from "@/components/card-visual";
import { LANDING_BENEFIT_SCENARIOS } from "@/lib/landing-benefit-scenarios";

const SCENARIO_ROTATION_MS = 4_800;

function formatKrw(amount: number): string {
  return `${amount.toLocaleString("ko-KR")}원`;
}

function RisingLine({
  text,
  line,
  accent = false,
  reduced,
}: {
  text: string;
  line: number;
  accent?: boolean;
  reduced: boolean | null;
}) {
  return (
    <span className={`heroTitleLine ${accent ? "heroTitleAccent" : ""}`}>
      {text.split(" ").map((word, index) => (
        <motion.span
          className="heroRiseWord"
          key={`${word}-${index}`}
          initial={reduced ? false : { opacity: 0, y: "118%", rotate: 2 }}
          animate={{ opacity: 1, y: "0%", rotate: 0 }}
          transition={{
            delay: 0.12 + line * 0.13 + index * 0.07,
            duration: 0.72,
            ease: [0.16, 1, 0.3, 1],
          }}
        >
          {word}
        </motion.span>
      ))}
    </span>
  );
}

function RevealHeading({
  children,
  reduced,
}: {
  children: string;
  reduced: boolean | null;
}) {
  return (
    <motion.h2
      initial={reduced ? false : { opacity: 0, y: 44, filter: "blur(7px)" }}
      whileInView={{ opacity: 1, y: 0, filter: "blur(0px)" }}
      viewport={{ once: true, amount: 0.55 }}
      transition={{ duration: 0.78, ease: [0.16, 1, 0.3, 1] }}
    >
      {children}
    </motion.h2>
  );
}

export default function LandingPage() {
  const router = useRouter();
  const reduced = useReducedMotion();
  const { scrollYProgress } = useScroll();
  const [activeScenarioIndex, setActiveScenarioIndex] = useState(0);
  const [scenarioPaused, setScenarioPaused] = useState(false);
  const [rotationEpoch, setRotationEpoch] = useState(0);
  const activeScenario = LANDING_BENEFIT_SCENARIOS[activeScenarioIndex];
  const additionalBenefitKrw =
    activeScenario.kbBenefitKrw - activeScenario.actualBenefitKrw;

  useEffect(() => {
    if (reduced || scenarioPaused) return;
    const timer = window.setInterval(() => {
      setActiveScenarioIndex(
        (current) => (current + 1) % LANDING_BENEFIT_SCENARIOS.length,
      );
    }, SCENARIO_ROTATION_MS);
    return () => window.clearInterval(timer);
  }, [reduced, rotationEpoch, scenarioPaused]);

  function enterExperience() {
    router.push("/login");
  }

  function selectScenario(index: number) {
    setActiveScenarioIndex(index);
    setRotationEpoch((current) => current + 1);
  }

  function moveScenario(direction: -1 | 1) {
    setActiveScenarioIndex(
      (current) =>
        (current + direction + LANDING_BENEFIT_SCENARIOS.length) %
        LANDING_BENEFIT_SCENARIOS.length,
    );
    setRotationEpoch((current) => current + 1);
  }

  function toggleScenarioRotation() {
    setScenarioPaused((current) => !current);
    setRotationEpoch((current) => current + 1);
  }

  return (
    <main className="landing">
      <motion.div
        className="landingProgress"
        style={{ scaleX: reduced ? 0 : scrollYProgress }}
        aria-hidden="true"
      />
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
            <RisingLine text="KB Re:Turn" line={0} accent reduced={reduced} />
            <RisingLine text="놓친 혜택을" line={1} reduced={reduced} />
            <RisingLine text="확인하고" line={2} reduced={reduced} />
            <RisingLine text="다음 결제부터" line={3} reduced={reduced} />
            <RisingLine text="더 챙겨요." line={4} reduced={reduced} />
          </h1>
          <p className="heroDescription">
            지난 결제에서 놓친 혜택을 확인하고, 다음 결제에 더 유리한
            KB카드를 알아보세요. 받을 수 있는 금액과 이용 조건도 함께 알려드려요.
          </p>
          <div className="heroActions">
            <button
              className="primaryButton heroButton"
              type="button"
              onClick={enterExperience}
            >
              살펴보러 가기
              <ArrowRight size={19} />
            </button>
          </div>
          <p className="syntheticNotice">
            <Fingerprint size={14} />
            개인정보 입력 없이 구성된 소비 프로필로 바로 시작합니다.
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
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                className="heroBenefitContent"
                key={activeScenario.id}
                initial={reduced ? false : { opacity: 0, y: 18, filter: "blur(5px)" }}
                animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                exit={{ opacity: 0, y: -14, filter: "blur(4px)" }}
                transition={{ duration: 0.38, ease: [0.16, 1, 0.3, 1] }}
              >
                <span>이번 결제에서</span>
                <strong>+{formatKrw(additionalBenefitKrw)}</strong>
                <small>더 받을 수 있었어요</small>
                <em>{activeScenario.cardName} 이용 시</em>
              </motion.div>
            </AnimatePresence>
          </div>
          <StarFriend
            friend="kiki"
            pose={1}
            motion="action"
            className="heroCoach"
          />
          <div className="heroCardVisual">
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                className="heroCardSwap"
                key={activeScenario.id}
                initial={reduced ? false : { opacity: 0, rotate: 7, y: 28, scale: 0.94 }}
                animate={{ opacity: 1, rotate: -6, y: 0, scale: 1 }}
                exit={{
                  opacity: 0,
                  rotate: -12,
                  y: -20,
                  scale: 0.95,
                  transition: { duration: 0.24 },
                }}
                transition={{ duration: 0.46, ease: [0.16, 1, 0.3, 1] }}
              >
                <CardVisual
                  name={activeScenario.cardName}
                  code={activeScenario.cardCode}
                  accent={activeScenario.accent}
                  size="large"
                />
              </motion.div>
            </AnimatePresence>
          </div>
        </div>

        <div className="heroProof">
          <span>신뢰정직 · 검증된 카드 혜택 기준</span>
          <span>전문성 · 계산근거 100%</span>
          <span>고객중심 · 실제 혜택 원장 비교</span>
        </div>
      </section>

      <motion.section
        className="landingMoment"
        initial={reduced ? false : { opacity: 0, y: 56 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.28 }}
        transition={{ duration: 0.78, ease: [0.16, 1, 0.3, 1] }}
      >
        <div className="momentHeader">
          <div>
            <span>지난 결제 혜택 비교</span>
            <strong>이 결제, KB카드였다면 얼마나 더 받았을까요?</strong>
          </div>
          <div className="scenarioControls" aria-label="혜택 장면 순환 제어">
            <button
              type="button"
              onClick={() => moveScenario(-1)}
              aria-label="이전 혜택 장면"
            >
              <ChevronLeft size={18} />
            </button>
            <strong>
              {String(activeScenarioIndex + 1).padStart(2, "0")}
              <span>/ {LANDING_BENEFIT_SCENARIOS.length}</span>
            </strong>
            <button
              type="button"
              onClick={() => moveScenario(1)}
              aria-label="다음 혜택 장면"
            >
              <ChevronRight size={18} />
            </button>
            <button
              type="button"
              className="scenarioPause"
              onClick={toggleScenarioRotation}
              disabled={Boolean(reduced)}
              aria-label={
                scenarioPaused ? "혜택 장면 자동 순환 재생" : "혜택 장면 자동 순환 일시정지"
              }
            >
              {scenarioPaused || reduced ? <Play size={15} /> : <Pause size={15} />}
            </button>
          </div>
        </div>
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            className="momentScenario"
            key={activeScenario.id}
            initial={
              reduced
                ? false
                : { opacity: 0, y: 34, filter: "blur(8px)" }
            }
            animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
            exit={
              reduced
                ? { opacity: 0 }
                : { opacity: 0, y: -22, filter: "blur(6px)" }
            }
            transition={{ duration: 0.46, ease: [0.16, 1, 0.3, 1] }}
            aria-live="polite"
          >
            <div className="momentMeta">
              <div>
                <span>
                  {activeScenario.persona} · {activeScenario.occurredAgo}
                </span>
                <strong>
                  {activeScenario.merchant} · 타사 카드{" "}
                  {formatKrw(activeScenario.amountKrw)}
                </strong>
              </div>
              <div className="momentCard">
                <CardVisual
                  name={activeScenario.cardName}
                  code={activeScenario.cardCode}
                  accent={activeScenario.accent}
                  size="small"
                />
                <small>{activeScenario.cardName}</small>
              </div>
            </div>
            <div className="momentComparison">
              <div>
                <span>실제 받은 혜택</span>
                <strong>{formatKrw(activeScenario.actualBenefitKrw)}</strong>
              </div>
              <RotateCcw className="momentArrow" />
              <div className="momentBetter">
                <span>KB카드 이용 시 혜택</span>
                <strong>{formatKrw(activeScenario.kbBenefitKrw)}</strong>
              </div>
            </div>
            <p className="momentRecommendation">
              <span>
                <strong>{activeScenario.cardName}</strong>를 이용하셨다면
              </span>
              <b>{formatKrw(additionalBenefitKrw)} 더 받을 수 있었어요.</b>
              <small>({activeScenario.benefitCondition})</small>
            </p>
          </motion.div>
        </AnimatePresence>
        <div className="scenarioTimeline" aria-label="혜택 장면 선택">
          <motion.i
            key={`${activeScenario.id}-${rotationEpoch}-${scenarioPaused}`}
            initial={{ scaleX: 0 }}
            animate={{ scaleX: scenarioPaused || reduced ? 0 : 1 }}
            transition={{ duration: SCENARIO_ROTATION_MS / 1000, ease: "linear" }}
          />
          {LANDING_BENEFIT_SCENARIOS.map((scenario, index) => (
            <button
              type="button"
              className={index === activeScenarioIndex ? "active" : ""}
              key={scenario.id}
              onClick={() => selectScenario(index)}
              aria-label={`${index + 1}번 ${scenario.category} 혜택 장면`}
              aria-current={index === activeScenarioIndex ? "true" : undefined}
            >
              <span>{String(index + 1).padStart(2, "0")}</span>
              <strong>{scenario.category}</strong>
            </button>
          ))}
        </div>
      </motion.section>

      <motion.section
        className="landingSystem"
        id="how-it-works"
        initial={reduced ? false : { opacity: 0 }}
        whileInView={{ opacity: 1 }}
        viewport={{ once: true, amount: 0.15 }}
        transition={{ duration: 0.7 }}
      >
        <div className="sectionLead">
          <p className="eyebrow">DETERMINISTIC BY DESIGN</p>
          <RevealHeading reduced={reduced}>AI가 금액을 상상하지 않도록.</RevealHeading>
          <p>
            전문성과 신뢰정직의 원칙 아래 혜택 계산은 버전이 고정된 정책 엔진이,
            AI는 고객의 질문을 이해하고 결과를 설명하는 일만 맡습니다.
          </p>
        </div>
        <div className="systemFlow">
          <motion.article
            initial={reduced ? false : { opacity: 0, y: 34 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.5 }}
            transition={{ duration: 0.62, delay: 0.05 }}
          >
            <span>01</span>
            <Database />
            <h3>거래 원장 수신</h3>
            <p>승인·취소·정정을 멱등하게 기록하고 실제 수혜액을 보존합니다.</p>
          </motion.article>
          <motion.article
            initial={reduced ? false : { opacity: 0, y: 34 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.5 }}
            transition={{ duration: 0.62, delay: 0.14 }}
          >
            <span>02</span>
            <RotateCcw />
            <h3>정책 기준시점 대사</h3>
            <p>실적, 한도, 제외조건과 정책 기준시점을 순서대로 반영합니다.</p>
          </motion.article>
          <motion.article
            initial={reduced ? false : { opacity: 0, y: 34 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.5 }}
            transition={{ duration: 0.62, delay: 0.23 }}
          >
            <span>03</span>
            <Sparkles />
            <h3>다음 행동 안내</h3>
            <p>추가 소비 없이 보유 카드와 예정 지출 안에서 최선의 선택을 안내합니다.</p>
          </motion.article>
        </div>
      </motion.section>

      <motion.section
        className="landingCrew"
        initial={reduced ? false : { opacity: 0 }}
        whileInView={{ opacity: 1 }}
        viewport={{ once: true, amount: 0.18 }}
        transition={{ duration: 0.72 }}
      >
        <div className="sectionLead">
          <p className="eyebrow">STAR FRIENDS · HABIT COACHING</p>
          <RevealHeading reduced={reduced}>
            혜택의 순간마다, 다른 친구가 함께해요.
          </RevealHeading>
          <p>
            고객중심의 안내 원칙으로, 행동을 이끄는 키키부터 성장을 기록하는
            콜리까지 각자의 성격에 맞는 금융습관 역할로 고객 여정을 함께합니다.
          </p>
        </div>
        <StarFriendsCrew />
      </motion.section>

      <motion.section
        className="landingMap"
        initial={reduced ? false : { opacity: 0, y: 42 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.16 }}
        transition={{ duration: 0.82, ease: [0.16, 1, 0.3, 1] }}
      >
        <div className="mapIllustration">
          <div className="mapRoad roadOne" />
          <div className="mapRoad roadTwo" />
          <div className="mapLiveStamp">
            <i />
            <span>주변 혜택 탐색 중</span>
          </div>
          <div className="mapSignalLayer" aria-label="지도 혜택 장면 선택">
            {LANDING_BENEFIT_SCENARIOS.map((scenario, index) => (
              <button
                type="button"
                className={index === activeScenarioIndex ? "active" : ""}
                style={{
                  left: `${scenario.mapX}%`,
                  top: `${scenario.mapY}%`,
                }}
                key={scenario.id}
                onClick={() => selectScenario(index)}
                aria-label={`${scenario.merchant} 혜택 보기`}
                aria-current={
                  index === activeScenarioIndex ? "true" : undefined
                }
              >
                {String(index + 1).padStart(2, "0")}
              </button>
            ))}
          </div>
          <motion.div
            className="mapActivePin"
            animate={{
              left: `${activeScenario.mapX}%`,
              top: `${activeScenario.mapY}%`,
            }}
            transition={{
              type: "spring",
              stiffness: 125,
              damping: 18,
              mass: 0.7,
            }}
            aria-hidden="true"
          >
            <span>{activeScenario.glyph}</span>
          </motion.div>
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              className={`mapMerchantLabel ${
                activeScenario.mapX < 48 ? "labelRight" : "labelLeft"
              }`}
              key={activeScenario.id}
              initial={
                reduced
                  ? false
                  : { opacity: 0, y: 22, scale: 0.96, filter: "blur(6px)" }
              }
              animate={{
                opacity: 1,
                y: 0,
                scale: 1,
                filter: "blur(0px)",
              }}
              exit={{ opacity: 0, y: -12, scale: 0.98 }}
              transition={{ duration: 0.38, ease: [0.16, 1, 0.3, 1] }}
              aria-live="polite"
            >
              <small>
                {activeScenario.distanceM}m · {activeScenario.category} ·{" "}
                {String(activeScenarioIndex + 1).padStart(2, "0")}/10
              </small>
              <strong>{activeScenario.merchant}</strong>
              <span>
                {activeScenario.cardName} · {formatKrw(activeScenario.kbBenefitKrw)}
              </span>
              <em>내 보유 카드 중 가장 큰 혜택</em>
            </motion.div>
          </AnimatePresence>
          <div className="mapSequenceTicker">
            <span>혜택 추천 순회 중</span>
            <strong>{activeScenario.persona}</strong>
          </div>
        </div>
        <div className="sectionLead sectionLeadLight">
          <p className="eyebrow">BENEFIT NAVIGATION</p>
          <RevealHeading reduced={reduced}>
            혜택을 찾아다니지 않아도, 지도가 먼저 알려줘요.
          </RevealHeading>
          <p>
            공공 가맹점 정보와 카드 이용내역을 연결해, 매장마다 내 보유
            KB카드 중 혜택이 가장 큰 카드를 알려드려요.
          </p>
          <div className="mapChecks">
            <span><Check size={16} /> 공공데이터 출처 추적</span>
            <span><Check size={16} /> 잔여 할인한도 반영</span>
          </div>
        </div>
      </motion.section>

      <motion.section
        className="landingFinal"
        initial={reduced ? false : { opacity: 0, y: 44 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.38 }}
        transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
      >
        <MapPinned size={26} />
        <RevealHeading reduced={reduced}>
          이번 달, 혜택을 얼마나 잘 챙기고 있을까요?
        </RevealHeading>
        <p>세상을 바꾸는 금융, 가장 신뢰받는 평생금융파트너의 기준으로 안내합니다.</p>
        <button
          className="primaryButton"
          type="button"
          onClick={enterExperience}
        >
          혜택 살펴보러 가기
          <ArrowRight size={19} />
        </button>
      </motion.section>
      <footer className="landingFooter">
        <strong>ⓒ The 8th Future Finance A.I. Challenge</strong>
        <i aria-hidden="true">|</i>
        <span>All Rights Reserved</span>
      </footer>
    </main>
  );
}
