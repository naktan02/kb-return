/**
 * KB 브랜드 표식과 스타프렌즈의 허용된 이미지·동작을 제공한다.
 * 캐릭터 원본 자산은 변형하지 않고, 표정 선택과 움직임은 CSS 클래스만 조합한다.
 */
import type { CSSProperties } from "react";

export type StarFriendName = "kiki" | "ager" | "bibi" | "lamu" | "collie";
export type StarFriendMotion = "action" | "curious" | "care" | "groove" | "grow";

const starFriends: Record<
  StarFriendName,
  {
    name: string;
    trait: string;
    images: readonly [string, string, string, string];
    motion: StarFriendMotion;
  }
> = {
  kiki: {
    name: "루나키키",
    trait: "다음 행동을 이끄는 열정 행동대장",
    images: [
      "/brand/starfriends-kiki-pose-0.png",
      "/brand/starfriends-kiki-pose-1.png",
      "/brand/starfriends-kiki-pose-2.png",
      "/brand/starfriends-kiki-pose-3.png",
    ],
    motion: "action",
  },
  ager: {
    name: "포스아거",
    trait: "새 혜택을 탐색하는 호기심 대장",
    images: [
      "/brand/starfriends-bibi-pose-0.png",
      "/brand/starfriends-bibi-pose-1.png",
      "/brand/starfriends-bibi-pose-2.png",
      "/brand/starfriends-bibi-pose-3.png",
    ],
    motion: "curious",
  },
  bibi: {
    name: "심쿵비비",
    trait: "혜택을 다정하게 챙기는 금융습관 코치",
    images: [
      "/brand/starfriends-lamu-pose-0.png",
      "/brand/starfriends-lamu-pose-1.png",
      "/brand/starfriends-lamu-pose-2.png",
      "/brand/starfriends-lamu-pose-3.png",
    ],
    motion: "care",
  },
  lamu: {
    name: "롤로라무",
    trait: "소비계획을 긍정적으로 풀어주는 안내자",
    images: [
      "/brand/starfriends-collie-pose-0.png",
      "/brand/starfriends-collie-pose-1.png",
      "/brand/starfriends-collie-pose-2.png",
      "/brand/starfriends-collie-pose-3.png",
    ],
    motion: "groove",
  },
  collie: {
    name: "멜랑콜리",
    trait: "매달의 성장을 차분히 기록하는 코치",
    images: [
      "/brand/starfriends-mello-pose-0.png",
      "/brand/starfriends-mello-pose-1.png",
      "/brand/starfriends-mello-pose-2.png",
      "/brand/starfriends-mello-pose-3.png",
    ],
    motion: "grow",
  },
};

export function KBBrand({
  inverse = false,
  label = "KB Re:Turn",
}: {
  inverse?: boolean;
  label?: string;
}) {
  const longLabel = label !== "KB Re:Turn";

  return (
    <div
      className={`kbBrand ${inverse ? "kbBrandInverse" : ""} ${
        longLabel ? "kbBrandLong" : ""
      }`}
      aria-label={`KB금융그룹 ${label}`}
    >
      <span className="kbSymbol" aria-hidden="true" />
      <span className="kbBrandText">{label}</span>
    </div>
  );
}

export function StarCoach({
  pose = 1,
  className = "",
}: {
  pose?: 0 | 1 | 2 | 3;
  className?: string;
}) {
  return <StarFriend friend="bibi" pose={pose} className={className} />;
}

export function StarFriend({
  friend = "bibi",
  pose = 0,
  motion,
  className = "",
}: {
  friend?: StarFriendName;
  pose?: 0 | 1 | 2 | 3;
  motion?: StarFriendMotion;
  className?: string;
}) {
  const meta = starFriends[friend];
  return (
    <span
      className={`starCoach starFriend starFriendMotion--${motion ?? meta.motion} ${className}`}
      style={
        {
          "--pose": pose,
          "--friend-image": `url("${meta.images[pose]}")`,
        } as CSSProperties
      }
      role="img"
      aria-label={`${meta.name}, ${meta.trait}`}
    >
      <span className="starFriendSprite" aria-hidden="true" />
    </span>
  );
}

export function StarFriendsCrew() {
  return (
    <div className="starFriendsCrew" aria-label="KB 스타프렌즈 역할 소개">
      {(Object.keys(starFriends) as StarFriendName[]).map((friend, index) => {
        const meta = starFriends[friend];
        return (
          <article key={friend}>
            <StarFriend friend={friend} pose={(index % 4) as 0 | 1 | 2 | 3} />
            <strong>{meta.name}</strong>
            <span>{meta.trait}</span>
          </article>
        );
      })}
    </div>
  );
}

export function StarFriendsGroup({ className = "" }: { className?: string }) {
  return (
    <span
      className={`starFriendsGroup ${className}`}
      aria-label="KB금융그룹 스타프렌즈"
    >
      {(Object.keys(starFriends) as StarFriendName[]).map((friend, index) => (
        <StarFriend
          friend={friend}
          pose={(index % 4) as 0 | 1 | 2 | 3}
          key={friend}
        />
      ))}
    </span>
  );
}
