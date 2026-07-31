"use client";

/**
 * 서비스 가치를 설명하고 '혜택 살펴보러 가기'로 연결하는 공개 소개 화면이다.
 * 자동 순환 혜택 장면과 지도 미리보기는 같은 activeScenarioIndex를 공유해
 * 어느 영역을 보더라도 카드·가맹점·금액이 서로 어긋나지 않게 한다.
 */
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
// 지도 아래의 좁은 업종 버튼에는 열 장면을 모두 넣지 않는다. 핵심 업종 다섯 개만
// 노출하되 인덱스로 원본 장면을 참조해 카드·금액 데이터가 복제되지 않게 한다.
const MAP_PREVIEW_SCENARIO_INDICES = [0, 2, 7, 8, 9] as const;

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
  // 단어를 한꺼번에 투명도 전환하지 않고 순차 진입시켜 첫 화면의 메시지 계층을
  // 만든다. reduced-motion에서는 초기 이동값을 제거해 내용이 즉시 보인다.
  return (
    <span
      className={`heroTitleLine ${
        accent ? "heroTitleAccent" : "heroTitleMessage"
      }`}
    >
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
  // 아래 섹션 제목은 스크롤할 때 한 번만 등장한다. 재진입 때마다 반복하면
  // 긴 소개 화면을 읽을 때 시선이 흔들리므로 viewport.once를 유지한다.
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
    // 수동으로 장면을 바꿀 때 rotationEpoch를 올려 4.8초 타이머를 처음부터 다시
    // 시작한다. 클릭 직후 자동 전환돼 사용자가 선택한 내용을 놓치지 않게 한다.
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
      {/* 1. 첫 화면: 제품 한 문장과 대표 혜택 장면으로 진입 행동을 만든다. */}
      <section className="landingHero">
        <header className="landingNav">
          <KBBrand />
          <span className="officialBadge">
            <ShieldCheck size={15} />
            국민의 평생 금융파트너
          </span>
        </header>

        <motion.div
          className="heroCopy"
          initial={reduced ? false : { opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: [0.2, 0.8, 0.2, 1] }}
        >
          <p className="eyebrow">KB AI Challenge 2026</p>
          <h1>
            <RisingLine text="KB Re:Turn" line={0} accent reduced={reduced} />
            <RisingLine text="고객의 잃어버린" line={1} reduced={reduced} />
            <RisingLine text="혜택도, 흩어진" line={2} reduced={reduced} />
            <RisingLine text="결제액도 KB로" line={3} reduced={reduced} />
            <RisingLine text="Re:Turn." line={4} reduced={reduced} />
          </h1>
          <p className="heroDescription">
            고객에게는 잃어버린 혜택을 되찾는 초개인화 경험을 제공합니다.
            흩어진 타사 결제액은 KB의 주거래 관계로 Re:Turn합니다.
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
            개인정보가 없는 소비내역을 사용합니다.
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
          <span>고객 혜택 최적화</span>
          <span>타사 결제액 KB 전환</span>
          <span>주거래 Lock-in 강화</span>
        </div>
      </section>

      {/* 2. 실제 결제와 KB카드 이용 시 금액을 열 가지 장면으로 순환 비교한다. */}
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
            <strong>받을 수 있었던 아쉬운 혜택이에요.</strong>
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

      {/* 3. 고객이 체감하는 세 단계만 보여주고 내부 기술 용어는 노출하지 않는다. */}
      <motion.section
        className="landingSystem"
        id="how-it-works"
        initial={reduced ? false : { opacity: 0 }}
        whileInView={{ opacity: 1 }}
        viewport={{ once: true, amount: 0.15 }}
        transition={{ duration: 0.7 }}
      >
        <div className="sectionLead">
          <p className="eyebrow">CUSTOMER VALUE · KB ECOSYSTEM</p>
          <RevealHeading reduced={reduced}>
            고객에게는 혜택을, KB 생태계에는 결제 관계를 되돌려요.
          </RevealHeading>
          <p>
            초개인화된 카드 선택으로 고객의 일상 소비를 최적화하고, 타사에
            흩어진 결제액을 KB 주거래로 연결해 Lock-in을 강화합니다.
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
            <h3>지난 결제 확인</h3>
            <p>취소나 변경된 내역까지 빠뜨리지 않고 실제 받은 혜택을 확인해요.</p>
          </motion.article>
          <motion.article
            initial={reduced ? false : { opacity: 0, y: 34 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.5 }}
            transition={{ duration: 0.62, delay: 0.14 }}
          >
            <span>02</span>
            <RotateCcw />
            <h3>카드 혜택 비교</h3>
            <p>내가 지금 받을 수 있는 혜택이 큰 카드부터 골라볼 수 있어요.</p>
          </motion.article>
          <motion.article
            initial={reduced ? false : { opacity: 0, y: 34 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.5 }}
            transition={{ duration: 0.62, delay: 0.23 }}
          >
            <span>03</span>
            <Sparkles />
            <h3>KB 주거래로 연결</h3>
            <p>고객이 선택한 혜택을 다음 결제로 이어 KB카드 이용과 장기 관계를 만듭니다.</p>
          </motion.article>
        </div>
      </motion.section>

      {/* 4. 캐릭터는 장식이 아니라 상황별 다음 행동을 알려주는 역할로 소개한다. */}
      <motion.section
        className="landingCrew"
        initial={reduced ? false : { opacity: 0 }}
        whileInView={{ opacity: 1 }}
        viewport={{ once: true, amount: 0.18 }}
        transition={{ duration: 0.72 }}
      >
        <div className="sectionLead">
          <p className="eyebrow">STAR FRIENDS · 나의 금융습관 친구들</p>
          <RevealHeading reduced={reduced}>
            혜택의 순간마다, 다른 친구가 함께해요.
          </RevealHeading>
          <p>
            카드를 고를 때부터 월말 성적표를 받을 때까지, 스타프렌즈가
            다음에 할 일을 쉽고 친근하게 알려줘요.
          </p>
        </div>
        <StarFriendsCrew />
      </motion.section>

      {/* 5. 혜택처 미리보기는 위 비교 영역과 같은 장면 상태를 공유한다. */}
      <motion.section
        className="landingMap"
        initial={reduced ? false : { opacity: 0, y: 42 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.16 }}
        transition={{ duration: 0.82, ease: [0.16, 1, 0.3, 1] }}
      >
        <div className="mapIllustration">
          <div className="mapWater" aria-hidden="true" />
          <div className="mapCityBlocks" aria-hidden="true">
            {Array.from({ length: 12 }, (_, index) => (
              <i key={index} />
            ))}
          </div>
          <div className="mapRoad roadOne" />
          <div className="mapRoad roadTwo" />
          <div className="mapRoad roadThree" />
          <div className="mapRoad roadFour" />
          <span className="mapDistrict districtFinance" aria-hidden="true">
            여의도 금융가
          </span>
          <span className="mapDistrict districtIfc" aria-hidden="true">
            IFC · 더현대
          </span>
          <span className="mapDistrict districtAssembly" aria-hidden="true">
            국회의사당
          </span>
          <svg
            className="mapScanRoute"
            viewBox="0 0 1000 760"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            <motion.path
              d="M72 590C190 504 260 566 352 470S510 286 626 342 770 476 932 190"
              initial={reduced ? false : { pathLength: 0, opacity: 0 }}
              whileInView={{ pathLength: 1, opacity: 1 }}
              viewport={{ once: true, amount: 0.42 }}
              transition={{ duration: 2.1, ease: [0.16, 1, 0.3, 1] }}
            />
          </svg>
          <div className="mapLiveStamp">
            <i />
            <span>우리 동네 혜택 찾는 중</span>
          </div>
          <div className="mapCoverageStamp">
            <strong>1km</strong>
            <span>10개 혜택처</span>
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
                <span>{scenario.glyph}</span>
                <small>{String(index + 1).padStart(2, "0")}</small>
              </button>
            ))}
          </div>
          <motion.div
            className="mapActiveRadar"
            animate={{
              left: `${activeScenario.mapX}%`,
              top: `${activeScenario.mapY}%`,
            }}
            transition={{
              type: "spring",
              stiffness: 105,
              damping: 20,
              mass: 0.8,
            }}
            aria-hidden="true"
          >
            <i />
          </motion.div>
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
              <div className="mapMerchantMeta">
                <small>
                  {activeScenario.distanceM}m · {activeScenario.category}
                </small>
                <span>보유 카드 1순위</span>
              </div>
              <strong className="mapMerchantName">{activeScenario.merchant}</strong>
              <div className="mapRecommendation">
                <CardVisual
                  name={activeScenario.cardName}
                  code={activeScenario.cardCode}
                  accent={activeScenario.accent}
                  size="small"
                />
                <div className="mapRecommendationCopy">
                  <small>이 매장에서</small>
                  <b>{formatKrw(activeScenario.kbBenefitKrw)} 혜택</b>
                  <span>{activeScenario.cardName}</span>
                </div>
              </div>
              <em>{activeScenario.benefitCondition}</em>
            </motion.div>
          </AnimatePresence>
          <div className="mapSequenceTicker">
            <span>
              {String(activeScenarioIndex + 1).padStart(2, "0")} /{" "}
              {LANDING_BENEFIT_SCENARIOS.length}
            </span>
            <strong>{activeScenario.persona}</strong>
          </div>
        </div>
        <div className="sectionLead sectionLeadLight">
          <p className="eyebrow">BENEFIT NAVIGATION</p>
          <RevealHeading reduced={reduced}>
            가까운 곳에서 혜택을 받아 볼까요?
          </RevealHeading>
          <p>
            가고 싶은 곳을 업종별로 둘러보고 콕 눌러 보세요. 내 카드 중 잘
            맞는 카드를 먼저 골라드릴게요.
          </p>
          <div className="mapCategoryPreview" aria-label="혜택처 업종 미리보기">
            {MAP_PREVIEW_SCENARIO_INDICES.map((scenarioIndex) => {
              const scenario = LANDING_BENEFIT_SCENARIOS[scenarioIndex];
              return (
                <button
                  type="button"
                  className={
                    activeScenarioIndex === scenarioIndex ? "active" : ""
                  }
                  key={scenario.id}
                  onClick={() => selectScenario(scenarioIndex)}
                  aria-pressed={activeScenarioIndex === scenarioIndex}
                >
                  <span>{scenario.glyph}</span>
                  {scenario.category}
                </button>
              );
            })}
          </div>
          <div className="mapChecks">
            <span>
              <Check size={17} /> 내 주변 혜택을 차곡차곡 보여줘요
            </span>
            <span>
              <Check size={17} /> 내 카드 중 잘 맞는 카드를 먼저 골라줘요
            </span>
          </div>
          <button className="mapExploreButton" type="button" onClick={enterExperience}>
            우리 동네 혜택 보러 가기
            <ArrowRight size={19} />
          </button>
        </div>
      </motion.section>

      {/* 6. 마지막 CTA는 소개를 모두 읽은 사용자의 단일 다음 행동이다. */}
      <motion.section
        className="landingFinal"
        initial={reduced ? false : { opacity: 0, y: 44 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, amount: 0.38 }}
        transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
      >
        <MapPinned size={26} />
        <RevealHeading reduced={reduced}>
          이제, KB로 Re:Turn할까요?
        </RevealHeading>
        <p>고객의 잃어버린 혜택도, 흩어진 결제액도 KB로 Re:Turn.</p>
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
