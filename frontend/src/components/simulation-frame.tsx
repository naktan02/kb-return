"use client";

import { BatteryFull, Signal, Wifi } from "lucide-react";
import { useEffect, useState } from "react";

// 페이지 이동 때마다 기기 전체가 다시 등장하지 않도록 한 번의 문서 수명 동안만
// 프레임 입장 모션을 사용한다. 화면 내부 전환은 AppShell의 페이지 모션이 담당한다.
let deviceFrameHasEntered = false;

/**
 * PC 시연에서 앱 화면을 실제 모바일 기기 안에 놓인 것처럼 보여주는 공통 프레임이다.
 * 화면이 좁아지면 테두리와 상태 영역을 제거해 실제 휴대전화의 전체 화면을 그대로 쓴다.
 */
export function SimulationFrame({ children }: { children: React.ReactNode }) {
  const [showEntrance] = useState(() => !deviceFrameHasEntered);
  const [deviceTime, setDeviceTime] = useState("--:--");

  useEffect(() => {
    deviceFrameHasEntered = true;
  }, []);

  useEffect(() => {
    // 시연 기기의 시각은 접속한 브라우저의 현재 시각을 사용한다. 분이 바뀐 뒤
    // 오래된 값이 남지 않도록 짧은 주기로 확인하되 초 단위 렌더링은 만들지 않는다.
    const updateDeviceTime = () => {
      const now = new Date();
      setDeviceTime(
        `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`,
      );
    };

    updateDeviceTime();
    const timer = window.setInterval(updateDeviceTime, 15_000);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div className="simulationStage">
      <section
        className={`simulationDevice${showEntrance ? " simulationDevice--enter" : ""}`}
        aria-label="KB Re:Turn 모바일 화면"
      >
        <div className="simulationScreen">
          <div className="simulationStatusBar" aria-hidden="true">
            <time dateTime={deviceTime === "--:--" ? undefined : deviceTime}>
              {deviceTime}
            </time>
            <span>KB Re:Turn</span>
            <span className="simulationStatusIcons">
              <Signal size={13} strokeWidth={2.2} />
              <Wifi size={13} strokeWidth={2.2} />
              <BatteryFull size={15} strokeWidth={2.2} />
            </span>
          </div>
          {children}
        </div>
      </section>
    </div>
  );
}
