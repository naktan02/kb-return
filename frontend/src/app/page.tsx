"use client";

import {
  ArrowRight,
  Check,
  Database,
  Fingerprint,
  MapPinned,
  RotateCcw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { motion, useReducedMotion, useScroll } from "motion/react";
import { useRouter } from "next/navigation";
import { KBBrand, StarFriend, StarFriendsCrew } from "@/components/brand";
import { CardVisual } from "@/components/card-visual";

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

  function enterExperience() {
    router.push("/login");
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
            <RisingLine text="결제 순간" line={2} reduced={reduced} />
            <RisingLine text="되돌려요." line={3} reduced={reduced} />
          </h1>
          <p className="heroDescription">
            고객의 행복을 먼저 생각해 승인 원장의 실제 수혜액과 거래시점
            KB국민카드 정책을 대사하고, 놓친 혜택과 다음 결제수단을 정확하게 안내합니다.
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
          <motion.div
            className="heroBenefit"
            animate={reduced ? undefined : { y: [0, -8, 0], scale: [1, 1.025, 1] }}
            transition={{ duration: 4.2, repeat: Infinity, ease: "easeInOut" }}
          >
            <span>이번 결제에서</span>
            <strong>+2,000원</strong>
            <small>거래시점 추가 혜택</small>
          </motion.div>
          <StarFriend
            friend="kiki"
            pose={1}
            motion="action"
            className="heroCoach"
          />
          <motion.div
            className="heroCardVisual"
            initial={reduced ? false : { opacity: 0, rotate: 8, y: 32 }}
            animate={
              reduced
                ? { opacity: 1, rotate: -6, y: 0 }
                : { opacity: 1, rotate: [-6, -3.5, -6], y: [0, -9, 0] }
            }
            transition={{
              opacity: { delay: 0.32, duration: 0.7 },
              rotate: { delay: 0.32, duration: 5.4, repeat: Infinity, ease: "easeInOut" },
              y: { delay: 0.32, duration: 5.4, repeat: Infinity, ease: "easeInOut" },
            }}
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
          <span>신뢰정직 · 정책 원장 버전관리</span>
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
        <div className="momentMeta">
          <span>20대 서비스 기획자 · 18분 전</span>
          <strong>스타벅스 강남R점 · 타사 카드 20,000원</strong>
        </div>
        <div className="momentComparison">
          <div>
            <span>실제 받은 혜택</span>
            <strong>0원</strong>
          </div>
          <RotateCcw className="momentArrow" />
          <div className="momentBetter">
            <span>KB 정책 적용 혜택</span>
            <strong>2,000원</strong>
          </div>
        </div>
        <p>
          노리2 체크카드의 커피 10% 할인 정책과 현재 실적·잔여한도를
          거래시점 기준으로 적용했습니다.
        </p>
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
          <RevealHeading reduced={reduced}>
            혜택을 찾아다니지 않아도, 지도가 먼저 알려줘요.
          </RevealHeading>
          <p>
            혁신주도와 동반성장의 관점에서 한국조폐공사 가맹점 기본정보와 기존
            가맹점 원장을 정규화해, 보유한 KB카드 중 가장 유리한 카드를 제시합니다.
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
